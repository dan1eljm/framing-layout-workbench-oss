import json
from pathlib import Path
import unittest
from unittest.mock import patch

import httpx

from workbench import siwc
from workbench.investigation import EvidenceTools


class SubscriptionTests(unittest.TestCase):
    def test_grant_is_separate_from_login(self):
        token=dict(token_type='Bearer',access_token='fixture',refresh_token='fixture',expires_in=3600)
        with self.assertRaises(siwc.ConnectionError):
            siwc.token_record({**token,'scope':'openid email'})
        self.assertEqual(set(siwc.token_record({**token,'scope':' '.join(siwc.PLAN)})['scopes']),siwc.PLAN)
        with self.assertRaises(siwc.ConnectionError):
            siwc.origin_url('https://example.invalid/revoke')

    def test_stream_and_catalog_use_only_plan_transport(self):
        def transport(request):
            self.assertEqual(request.headers['Authorization'],'Bearer synthetic-grant')
            self.assertEqual(request.url.host,'api.openai.com')
            if request.method=='GET':
                return httpx.Response(200,json={'models':[{'slug':'gpt-6.2-sol','visibility':'list'},
                                                          {'slug':'gpt-6.2-astra','visibility':'list'}]})
            payload=json.loads(request.content)
            self.assertEqual(payload['reasoning']['effort'],'max')
            self.assertFalse(payload['store'])
            self.assertTrue(payload['stream'])
            event={'type':'response.completed','response':{'status':'completed','output':[
                {'type':'message','content':[{'type':'output_text','text':'{"fixture":true}'}]}]}}
            return httpx.Response(200,text='data: '+json.dumps(event)+'\n\n')

        with httpx.Client(transport=httpx.MockTransport(transport)) as http:
            headers={'Authorization':'Bearer synthetic-grant'}
            name,effort=siwc.model(http,headers)
            self.assertEqual((name,effort),('gpt-6.2-astra','max'))
            answer=siwc.response(http,headers,name,effort,[{'role':'user','content':'fixture'}],'Read fixture')
            self.assertEqual(json.loads(siwc.text_result(answer)),{'fixture':True})

    def test_stream_limit_failure_is_not_retried(self):
        calls=[]
        def transport(request):
            calls.append(request)
            return httpx.Response(429)
        with httpx.Client(transport=httpx.MockTransport(transport)) as http:
            with self.assertRaisesRegex(siwc.ConnectionError,'limited'):
                siwc.response(http,{},'fixture','max',[{'role':'user','content':'fixture'}],'Read fixture')
        self.assertEqual(len(calls),1)

    def test_scoped_evidence_and_exact_calculations(self):
        tool=EvidenceTools({'d':{'pages':3,'sha256':'0'*64,'revision':'01',
                                'inventory':json.dumps([{'page':page} for page in range(1,4)])}},
                           Path('/synthetic'),lambda data:{'type':'input_image','image_url':'fixture'},
                           {('d',2)})
        with self.assertRaisesRegex(ValueError,'outside'):
            tool.invoke('inspect','{"document":"d","page":1,"action":"render"}')
        with self.assertRaisesRegex(ValueError,'outside'):
            tool.invoke('inventory','{"document":"../../etc"}')
        with patch('workbench.pdf.perform',return_value=b'fixture') as render:
            evidence,visual=tool.invoke('inspect','{"document":"d","page":2,"action":"render"}')
            self.assertEqual(evidence['page'],2)
            self.assertEqual(visual['type'],'input_image')
            self.assertEqual(tool.inspections,{('d',2)})
            self.assertEqual(render.call_args.args[0].parent,Path('/synthetic'))
        self.assertEqual(tool.invoke('calculate','{"terms":["12","-1/8","1/4"]}')[0],{'exact_inches':'97/8'})

    def test_model_can_choose_and_continue_after_evidence(self):
        tool=EvidenceTools({},Path('/synthetic'),None)
        outputs=[
            {'output':[{'type':'function_call','call_id':'c1','name':'calculate','namespace':'drawings',
                        'arguments':'{"terms":["2","1/4"]}'}]},
            {'output':[{'type':'message','content':[{'type':'output_text','text':'{"answer":"9/4"}'}]}]},
        ]
        with patch('workbench.siwc.response',side_effect=outputs) as mocked:
            result=tool.loop(None,lambda:{},'fixture','max',{'task':'calculate'},'test instructions')
        self.assertEqual(result,{'answer':'9/4'})
        replay=mocked.call_args.args[4][-1]
        self.assertEqual(replay['call_id'],'c1')
        self.assertIn('9/4',replay['output'][0]['text'])

    def test_loopback_registration_validates_pkce_and_signed_identity(self):
        import base64
        import hashlib
        import tempfile
        import threading
        import time
        from urllib.parse import parse_qs, urlencode, urlsplit
        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa
        from workbench import repo

        private_key = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
        jwk['kid'] = 'synthetic'
        parameters = {}
        issued = 'oaiapp_synthetic_flow'
        callback_results = []
        callback_workers = []

        def browser(url):
            parameters.update({key:values[0] for key,values in parse_qs(urlsplit(url).query).items()})
            self.assertEqual(parameters['client_id'],'dynamic_agent_client')
            def callback():
                values = {'client_id':issued,'code':'synthetic-code'}
                with httpx.Client(trust_env=False,timeout=3) as loopback:
                    for state in ('wrong-state',parameters['state']):
                        address = parameters['redirect_uri']+'?'+urlencode(dict(values,state=state))
                        callback_results.append(loopback.get(address).status_code)
            worker = threading.Thread(target=callback,daemon=True)
            callback_workers.append(worker)
            worker.start()
            return True

        def transport(request):
            url = str(request.url)
            if url==siwc.TOKEN:
                data = {key:values[0] for key,values in parse_qs(request.content.decode()).items()}
                expected = base64.urlsafe_b64encode(hashlib.sha256(data['code_verifier'].encode()).digest())
                self.assertEqual(expected.decode().rstrip('='),parameters['code_challenge'])
                self.assertEqual(data['redirect_uri'],parameters['redirect_uri'])
                self.assertEqual(data['client_id'],issued)
                now = int(time.time())
                token = jwt.encode({'iss':siwc.ISSUER,'aud':issued,'sub':'synthetic-user',
                                    'nonce':parameters['nonce'],'iat':now,'exp':now+60},
                                   private_key,algorithm='RS256',headers={'kid':'synthetic'})
                return httpx.Response(200,json={'token_type':'Bearer','scope':' '.join(siwc.PLAN),
                    'access_token':'test-token','refresh_token':'test-refresh',
                    'expires_in':3600,'id_token':token})
            if url==siwc.DISCOVERY:
                return httpx.Response(200,json={'issuer':siwc.ISSUER,'jwks_uri':siwc.ISSUER+'/keys'})
            self.assertEqual(url,siwc.ISSUER+'/keys')
            return httpx.Response(200,json={'keys':[jwk]})

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(repo,'ROOT',Path(directory)), patch.object(siwc.webbrowser,'open',side_effect=browser), patch.object(
                    siwc,'client',side_effect=lambda: httpx.Client(transport=httpx.MockTransport(transport))):
                siwc.authorize()
                with siwc.client() as http:
                    self.assertEqual(siwc.access(http),{'Authorization':'Bearer test-token'})
                self.assertEqual((Path(directory)/'siwc/account.json').stat().st_mode & 0o777,0o600)
                callback_workers[0].join(timeout=3)
                self.assertEqual(callback_results,[400,200])
