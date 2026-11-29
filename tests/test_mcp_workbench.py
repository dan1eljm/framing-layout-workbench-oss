"""Synthetic MCP handshake, tool, viewer contract and privacy checks."""
import base64
from pathlib import Path
import tempfile
import unittest

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from workbench import demo, repo
from workbench.mcp_server import URI, VerifiedAccount, create_server


class MCPWorkbenchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        root = repo.ROOT
        repo.ROOT = Path(self.directory.name)
        self.addCleanup(setattr,repo,'ROOT',root)
        self.addCleanup(self.directory.cleanup)
        repo.init()

    async def test_mcp_tools_and_ui_resource(self):
        with repo.connection() as db:
            db.execute("INSERT INTO projects(id,name,building,level,job,location) VALUES ('hidden','Hidden','','','','')")
        app = create_server().streamable_http_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as http:
                async with streamable_http_client('http://127.0.0.1:8769/mcp',http_client=http) as (read,write,_):
                    async with ClientSession(read,write) as session:
                        result = await session.initialize()
                        self.assertEqual(result.serverInfo.name,'Framing Layout Workbench')
                        tools = await session.list_tools()
                        viewer = next(tool for tool in tools.tools if tool.name=='open_blueprint')
                        self.assertEqual(viewer.meta['ui']['resourceUri'],URI)
                        listing = await session.call_tool('list_projects')
                        self.assertFalse(listing.isError,listing.content)
                        projects = listing.structuredContent['projects']
                        self.assertEqual([project['id'] for project in projects],['cedar'])
                        doc = projects[0]['drawings'][0]['id']
                        page = await session.call_tool('drawing_inventory',{'project':'cedar','document':doc})
                        self.assertEqual(page.structuredContent['pages'][0]['page'],1)
                        request = {'document':doc,'page':1,'action':'render','crop':[0,0,0.5,0.5]}
                        rendered = await session.call_tool('inspect_drawing',{'project':'cedar','request':request})
                        self.assertEqual(rendered.content[-1].mimeType,'image/png')
                        result = await session.call_tool('open_blueprint',{'project':'cedar','document':doc})
                        self.assertFalse(result.structuredContent['field_release'])
                        self.assertGreater(len(result.structuredContent['lines']),0)
                        self.assertTrue(base64.b64decode(result.meta['pageImage']).startswith(b'\x89PNG'))
                        resource = await session.read_resource(URI)
                        self.assertEqual(resource.contents[0].mimeType,'text/html;profile=mcp-app')
                        self.assertIn('ui/initialize',resource.contents[0].text)
                        hidden = await session.call_tool('drawing_inventory',{'project':'hidden','document':doc})
                        self.assertTrue(hidden.isError)
                        result = await session.call_tool('calculate_exact',{'request':{'endpoints':[['0','0'],['3','4']]}})
                        self.assertEqual(result.structuredContent['display_inches'],'5')

    async def test_oauth_missing_token_and_metadata(self):
        verifier = VerifiedAccount('https://accounts.example.invalid','https://accounts.example.invalid/jwks',
                                  'https://pilot.example.invalid/mcp','pilot-subject','pilot-client')
        app = create_server(verifier=verifier).streamable_http_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='https://pilot.example.invalid') as http:
                blocked = await http.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':'tools/list'})
                self.assertEqual(blocked.status_code,401,blocked.text)
                self.assertIn('resource_metadata',blocked.headers['www-authenticate'])
                metadata = await http.get('/.well-known/oauth-protected-resource/mcp')
                self.assertEqual(metadata.json()['resource'],'https://pilot.example.invalid/mcp')
        with self.assertRaises(ValueError):
            create_server(allowed=('private-project',))

    def test_uploaded_pdf_persists_across_startup(self):
        from fastapi.testclient import TestClient
        from workbench.app import app

        with TestClient(app,base_url='http://localhost') as client:
            project = client.post('/api/projects',json={'name':'Synthetic intake'}).json()['id']
            uploaded = client.post(f'/api/projects/{project}/documents',
                                   files={'file':('practice.pdf',demo.drawing(),'application/pdf')})
            self.assertEqual(uploaded.status_code,201)
        repo.init()
        with repo.connection() as db:
            document = repo.docs(db,project)[0]
        self.assertTrue(repo.folder(project).joinpath(document['sha256']+'.pdf').is_file())

    def test_oauth_signed_tokens_are_account_client_and_resource_bound(self):
        import time
        from types import SimpleNamespace
        from unittest.mock import Mock
        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa

        issuer = 'https://accounts.example.invalid'
        resource = 'https://pilot.example.invalid/mcp'
        verifier = VerifiedAccount(issuer,issuer+'/jwks',resource,'pilot-subject','pilot-client')
        key = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        verifier.keys = Mock()
        verifier.keys.get_signing_key_from_jwt.return_value = SimpleNamespace(key=key.public_key())
        claims = {'iss':issuer,'aud':resource,'sub':'pilot-subject','iat':int(time.time()),
                  'exp':int(time.time())+60,'scope':'blueprints:read','client_id':'pilot-client'}
        def signed(**changes):
            return jwt.encode({**claims,**changes},key,algorithm='RS256')
        self.assertEqual(verifier.decode(signed()).subject,'pilot-subject')
        for changes in ({'sub':'other'},{'aud':'https://another.example.invalid'},
                        {'client_id':'other'},{'scope':'unrelated'},{'exp':int(time.time())-30}):
            self.assertIsNone(verifier.decode(signed(**changes)),changes)

    async def test_authenticated_pilot_saves_only_an_unapproved_draft(self):
        from mcp.server.auth.provider import AccessToken

        class PilotVerifier:
            issuer = 'https://accounts.example.invalid'
            audience = 'https://pilot.example.invalid/mcp'

            async def verify_token(self, token):
                if token == 'synthetic-test-token':
                    return AccessToken(token=token,client_id='pilot-client',scopes=['blueprints:read'])

        with repo.connection() as db:
            db.execute("INSERT INTO projects(id,name,building,level,job,location) VALUES ('fixture','Fictional pilot','','','','')")
            repo.add_document(db,'fixture','practice.pdf','01','Architectural','A-101',demo.drawing())
            document = repo.docs(db,'fixture')[0]
        proposal = demo.proposal(document).model_copy(update={'provider':'subscription'})
        app = create_server(allowed=('fixture',),verifier=PilotVerifier()).streamable_http_app()
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                        headers={'Authorization':'Bearer synthetic-test-token'}) as http:
                async with streamable_http_client(PilotVerifier.audience,http_client=http) as (read,write,_):
                    async with ClientSession(read,write) as session:
                        await session.initialize()
                        args = {'project':'fixture','proposal':proposal.model_dump(mode='json')}
                        result = await session.call_tool('save_draft',args)
                        self.assertFalse(result.isError,result.content)
                        self.assertTrue(result.structuredContent['saved'])
                        self.assertFalse(result.structuredContent['field_release'])
                        await session.call_tool('save_draft',args)
        with repo.connection() as db:
            state = db.execute("SELECT state FROM jobs WHERE project='fixture'").fetchone()['state']
            logs = db.execute("SELECT count(*) FROM audit WHERE project='fixture' AND event='ChatGPT workspace draft saved'").fetchone()[0]
        self.assertEqual(state,'needs-review')
        self.assertEqual(logs,1)
