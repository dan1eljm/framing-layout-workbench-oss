"""Official loopback Sign in with ChatGPT and plan-authorized Responses transport."""
import base64
from contextlib import contextmanager
import fcntl
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4
import webbrowser

import httpx
import jwt

from . import repo

ISSUER = 'https://auth.openai.com'
RESOURCE = 'https://api.openai.com/v1'
TOKEN = ISSUER + '/api/accounts/oauth/token'
DISCOVERY = ISSUER + '/.well-known/openid-configuration'
SCOPES = 'openid profile email offline_access resource.invoke chatgpt.tokens.use.direct'
PLAN = {'resource.invoke', 'chatgpt.tokens.use.direct'}
APP_NAME = 'Framing Layout Workbench'
CLIENT_ID = re.compile(r'oaiapp_[A-Za-z0-9_-]{8,160}$')


class ConnectionError(RuntimeError):
    pass


@contextmanager
def private_store():
    directory = repo.ROOT / 'siwc'
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise ConnectionError('Credential directory must be accessible only to its owner')
    descriptor = os.open(directory / 'lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield directory


def read(path, default=None):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return default
    with os.fdopen(fd) as handle:
        if os.fstat(fd).st_mode & 0o077:
            raise ConnectionError('Unsafe credential file permissions')
        return json.load(handle)


def write(path, payload):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(payload, handle)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temporary,path)
        finally:
            temporary.unlink(missing_ok=True)


def client():
    return httpx.Client(follow_redirects=False, timeout=httpx.Timeout(90, connect=12))


def status(response):
    if response.is_success:
        return
    messages = {401:'ChatGPT authorization expired or was revoked',403:'ChatGPT plan permission was denied',
                429:'ChatGPT usage is limited. No retry or fallback was attempted.'}
    raise ConnectionError(messages.get(response.status_code,f'OpenAI returned HTTP {response.status_code}'))


def origin_url(value):
    url = urlsplit(value)
    if url.scheme != 'https' or url.netloc != 'auth.openai.com' or url.fragment:
        raise ConnectionError('Unexpected OAuth discovery endpoint')
    return value


def verified_identity(http, token, audience, nonce):
    discovery = http.get(DISCOVERY)
    status(discovery)
    configuration = discovery.json()
    if configuration['issuer'] != ISSUER:
        raise ConnectionError('Unexpected OpenAI issuer')
    jwks = http.get(origin_url(configuration['jwks_uri']))
    status(jwks)
    header = jwt.get_unverified_header(token)
    if header.get('alg') != 'RS256':
        raise ConnectionError('Unsupported ID token signing algorithm')
    keys = [key for key in jwks.json()['keys'] if key.get('kid') == header.get('kid') and key.get('kty')=='RSA']
    if len(keys) != 1:
        raise ConnectionError('Unable to identify the ID token signing key')
    claims = jwt.decode(token, jwt.PyJWK(keys[0]).key, algorithms=['RS256'], audience=audience,
                        issuer=ISSUER, options={'require':['iss','aud','sub','exp','iat','nonce']})
    if not isinstance(claims['nonce'],str) or not secrets.compare_digest(claims['nonce'],nonce):
        raise ConnectionError('OpenAI ID token nonce mismatch')
    if not isinstance(claims['sub'],str) or not claims['sub']:
        raise ConnectionError('Invalid OpenAI subject')
    if (isinstance(claims['aud'],list) and len(claims['aud'])>1 or 'azp' in claims) and claims.get('azp')!=audience:
        raise ConnectionError('Unexpected authorized party')
    return claims['sub']


def token_record(data, previous=None):
    if data.get('token_type','').lower()!='bearer':
        raise ConnectionError('Expected an OpenAI bearer token')
    scopes = data.get('scope','').split()
    access = data.get('access_token')
    refresh = data.get('refresh_token')
    expiry = data.get('expires_in')
    if not PLAN <= set(scopes):
        raise ConnectionError('Identity authenticated without a verified ChatGPT plan usage grant')
    if not access or not refresh or not isinstance(expiry,int) or not 0 < expiry <= 86400:
        raise ConnectionError('Incomplete OpenAI token response')
    return dict(previous or {}, access_token=access, refresh_token=refresh,
                scopes=scopes, expires=time.time()+expiry)


def authorize():
    state,nonce,verifier = (secrets.token_urlsafe(48) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    with private_store() as directory:
        previous = read(directory/'account.json')
        host = read(directory/'host.json')
        if host is None:
            host = f'urn:uuid:{uuid4()}'
            write(directory/'host.json',host)
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(5)
            super().setup()

        def log_message(self,*args):
            pass

        def do_GET(self):
            target = urlsplit(self.path)
            try:
                params = parse_qs(target.query,max_num_fields=20)
            except ValueError:
                params = {}
            valid = (target.path=='/auth/callback' and self.headers.get('Host')==f'127.0.0.1:{listener.server_port}'
                     and len(params.get('state',[]))==1 and secrets.compare_digest(params['state'][0],state))
            if valid:
                result.update(params)
            self.send_response(200 if valid else 400)
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.end_headers()
            self.wfile.write(b'Return to the application terminal for the sign-in result.' if valid else b'Invalid callback.')

    with HTTPServer(('127.0.0.1',0),Callback) as listener:
        listener.timeout=1
        redirect=f'http://127.0.0.1:{listener.server_port}/auth/callback'
        query=dict(client_id='dynamic_agent_client',agent_name_hint=APP_NAME,ext_agent_host_id=host,
                   response_type='code',redirect_uri=redirect,scope=SCOPES,resource=RESOURCE,state=state,
                   nonce=nonce,code_challenge_method='S256',code_challenge=challenge)
        if previous:
            query['client_id']=previous['client_id']
            del query['agent_name_hint']
        if not webbrowser.open(ISSUER+'/api/accounts/authorize?'+urlencode(query)):
            raise ConnectionError('Open a browser on this computer before starting local sign-in')
        deadline=time.monotonic()+180
        while not result and time.monotonic()<deadline:
            listener.handle_request()

    issued=result.get('client_id',[previous['client_id']] if previous else [])
    codes=result.get('code',[])
    if result.get('error') or len(issued)!=1 or not CLIENT_ID.fullmatch(issued[0]) or len(codes)!=1:
        raise ConnectionError('Sign-in canceled, expired, or did not return the expected registration')
    if previous and issued[0]!=previous['client_id']:
        raise ConnectionError('Unexpected change to the selected registration')
    with client() as http:
        response=http.post(TOKEN,data=dict(grant_type='authorization_code',client_id=issued[0],code=codes[0],
                                        code_verifier=verifier,redirect_uri=redirect,resource=RESOURCE))
        status(response)
        data=response.json()
        subject=verified_identity(http,data['id_token'],issued[0],nonce)
        record=token_record(data,{'client_id':issued[0],'subject':subject})
    with private_store() as directory:
        current=read(directory/'account.json')
        if ((previous and (previous['subject']!=subject or not current))
                or (current and current['subject']!=subject)):
            raise ConnectionError('The selected account changed while sign-in was in progress')
        write(directory/'account.json',record)


def access(http):
    with private_store() as directory:
        path=directory/'account.json'
        current=read(path)
        if not current or not PLAN <= set(current['scopes']):
            raise ConnectionError('An authorized ChatGPT plan is required')
        if current['expires'] <= time.time()+60:
            response=http.post(TOKEN,data=dict(grant_type='refresh_token',client_id=current['client_id'],
                                             refresh_token=current['refresh_token'],resource=RESOURCE))
            status(response)
            current=token_record(response.json(),current)
            write(path,current)
        return {'Authorization':'Bearer '+current['access_token']}


def logout():
    with private_store() as directory:
        path=directory/'account.json'
        current=read(path)
        if current is None:
            return
        try:
            with client() as http:
                discovery=http.get(DISCOVERY)
                status(discovery)
                response=http.post(origin_url(discovery.json()['revocation_endpoint']),
                                   data=dict(token=current['refresh_token'],token_type_hint='refresh_token',
                                             client_id=current['client_id']))
                status(response)
        except (httpx.HTTPError, ConnectionError, KeyError, ValueError):
            raise ConnectionError('Local credentials cleared. Confirm revocation in ChatGPT settings.') from None
        finally:
            path.unlink(missing_ok=True)


RANKED_MODELS=('gpt-6.2-astra','gpt-6.2-sol','gpt-6.1-terra','gpt-6-luna')


def model(http, headers):
    catalog=http.get(RESOURCE+'/models',headers=headers)
    status(catalog)
    items={item['slug'] for item in catalog.json()['models'] if item.get('visibility')=='list'}
    for name in RANKED_MODELS:
        if name in items:
            return name,'max'
    raise ConnectionError('No reviewed vision and reasoning model is available for this grant')


def response(http, headers, name, effort, messages, instructions, output_format=None, tools=None):
    payload={'model':name,'reasoning':{'effort':effort},'store':False,'stream':True,
             'input':messages,'instructions':instructions}
    if output_format:
        payload['text']={'format':output_format}
    if tools:
        payload['tools']=tools
    deadline=time.monotonic()+180
    total=0
    with http.stream('POST',RESOURCE+'/responses',headers=headers,json=payload) as stream:
        status(stream)
        for line in stream.iter_lines():
            total+=len(line)
            if total>4_000_000 or time.monotonic()>deadline:
                raise ConnectionError('The inference response exceeded its local budget')
            if not line.startswith('data: ') or line=='data: [DONE]':
                continue
            event=json.loads(line[6:])
            if event.get('type') in ('response.incomplete','response.failed','error','response.refusal.delta','response.refusal.done'):
                raise ConnectionError('ChatGPT did not complete the authorized request')
            if event.get('type')=='response.completed':
                result=event['response']
                if result.get('status')!='completed':
                    raise ConnectionError('Incomplete response')
                return result
    raise ConnectionError('The response closed before ChatGPT reported completion')


def text_result(result):
    parts=[]
    for item in result.get('output',[]):
        if item.get('type')=='message':
            for content in item.get('content',[]):
                if content.get('type')=='refusal':
                    raise ConnectionError('ChatGPT declined the request')
                if content.get('type')=='output_text':
                    parts.append(content['text'])
    if not parts:
        raise ConnectionError('ChatGPT returned no text proposal')
    return ''.join(parts)
