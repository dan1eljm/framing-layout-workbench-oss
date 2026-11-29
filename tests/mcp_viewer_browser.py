"""Replay an MCP Apps host result and exercise the actual embedded HTML."""
import html
import json
import os
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright

from workbench import repo
from workbench.mcp_server import create_server


async def widget_contract():
    with tempfile.TemporaryDirectory() as folder:
        previous = repo.ROOT
        repo.ROOT = Path(folder)
        try:
            repo.init()
            with repo.connection() as db:
                document = repo.docs(db,'cedar')[0]
            result = await create_server().call_tool('open_blueprint',{'project':'cedar','document':document['id']})
            return result.model_dump(by_alias=True,mode='json')
        finally:
            repo.ROOT = previous


def main():
    import asyncio

    payload = asyncio.run(widget_contract())
    widget = Path(__file__).resolve().parents[1] / 'workbench/static/mcp_viewer.html'
    payload_text = json.dumps(payload).replace('<','\\u003c')
    host = f"""<script>
    window.addEventListener('message', event => {{
      if (event.data.method === 'ui/initialize') event.source.postMessage({{
        jsonrpc:'2.0',id:event.data.id,result:{{protocolVersion:'2026-01-26'}}
      }}, '*');
      if (event.data.method === 'ui/notifications/initialized') event.source.postMessage({{
        jsonrpc:'2.0',method:'ui/notifications/tool-result',params:{payload_text}
      }}, '*');
    }});
    </script><iframe title="Workbench" style="width:96%;height:700px" srcdoc="{html.escape(widget.read_text(),quote=True)}"></iframe>"""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'))
        for width in (390,820):
            page = browser.new_page(viewport={'width':width,'height':850})
            page.set_content(host)
            frame = page.frame_locator('iframe')
            frame.get_by_text('Unapproved draft. Do not use for field layout.').wait_for()
            assert frame.locator('svg line').count() > 0
            assert frame.locator('#page').evaluate('(image) => image.complete && image.naturalWidth > 0')
            before = frame.locator('#details').inner_text()
            frame.get_by_label('Instruction language').select_option('es')
            assert frame.locator('#details').inner_text() != before
            frame.get_by_role('button',name='Zoom in').click()
            assert frame.locator('#drawing').evaluate('(el) => el.style.width') == '125%'
            frame.get_by_role('button',name='Overlays').click()
            assert not frame.locator('#overlay').is_visible()
            page.close()
        browser.close()


if __name__=='__main__':
    main()
