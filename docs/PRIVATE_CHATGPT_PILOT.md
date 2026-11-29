# Private ChatGPT pilot

Checked November 29, 2026. The service in this branch is a locally tested proof of concept. It has no hosted endpoint, account connection, or public listing.

## What personal ChatGPT Plus can do today

Plus does not have a documented self-serve path for installing this custom MCP app. OpenAI documents full custom MCP for Business and Enterprise/Edu on ChatGPT web and limited read/fetch connections for Pro. OpenAI says custom MCP connections are configured on web only. The docs do not establish that this private app can be opened and used end to end in the native iPhone or iPad ChatGPT app. A new private custom GPT is also unavailable on personal plans under the current creation rules. Creating a private GitHub repository or installing the GitHub connector does not enable a separate MCP app.

- [Custom MCP account and mobile limits](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
- [Current custom GPT creation rules](https://help.openai.com/en/articles/8554397-creating-and-editing-gpts)

### Use your current Plus plan on iPhone or iPad

1. Start with a fictional drawing. On the computer running Workbench, open the drawing and choose **Save page image**. Repeat for any referenced sheets and details.
2. Move the images to **Files** or **Photos** on your iPhone or iPad. Open the native ChatGPT app. Start a new chat or create a private Project if you want the conversation grouped with its files.
3. Tap **+**, attach the PNGs, and ask ChatGPT to list each visible dimension with the sheet it comes from, flag conflicts, and give a draft only. Ask it to identify what additional pages or crops it needs. Use the image files so the framing lines are available visually in the conversation.
4. Compare the draft with the original plan in Workbench. Keep approval with the superintendent. The native chat workflow uses shared images and text. It has no connection to the Workbench widget, automatic drawing lookup, or Workbench project database.

Use only explicitly authorized drawings. On a personal account, consider **Settings → Data Controls → Improve the model for everyone** before sharing sensitive drawings. Turning that setting off does not prevent processing or retention. [Data controls](https://help.openai.com/en/articles/7730893-data-controls-faq)

## What the proof of concept implements

| Requested feature | Current evidence |
|---|---|
| Private connection | Local or single-identity OAuth resource server. Tests verify discovery, missing-token rejection, token signature, subject, audience, client, and scope. A live identity provider and ChatGPT handshake are pending. |
| PDF intake | Use the existing Workbench upload on a computer. Tests verify upload, immutable PDF persistence and retrieval after restart. Direct file handoff from ChatGPT to the backend has not been implemented. |
| Drawing inspection | MCP tools list selected projects and sheets, render pages or crops, read positioned text, vectors, OCR and annotations, and check exact dimensions. |
| Interactive widget | HTML resource uses the MCP Apps bridge. Local mobile-width Chromium smoke tests cover render, zoom, language and overlay visibility. Native ChatGPT rendering is unverified. |
| Reasoning | ChatGPT is the intended interpreter. Prompt instructions direct it to inspect related sheets and verify claims. The server runs no model, and local tests exercise MCP tool calls without claiming model autonomy. |
| Persistent projects | Uses the existing SQLite and PDF store. The authenticated tool can save valid drafts to authorized non-practice projects. Approval stays locked. |
| Billing | No separately billed OpenAI inference is called by the MCP server. Hosted ChatGPT reasoning and its limits would be part of the eligible chat experience. Plus alone cannot enable this plugin. |
| Hosting | Unauthenticated mode binds to loopback, exposes the fictional project, and is for local testing. The remote path requires OAuth with HTTPS reachability or a compatible secure tunnel. No host or tunnel has been provisioned. |

## If you later have an eligible workspace

You will need a workspace admin or owner for a private pilot. Do not upgrade or buy anything just to run the checks.

1. Ask the technical operator to supply the test server URL and the OAuth sign-in provider. Use a fictional project at first. No URL exists for this local build yet.
2. On a computer, go to **ChatGPT on the web**. Switch to the eligible workspace from the account menu. Open **Plugins**, click **+**, then **Add custom MCP server**. If that choice is missing, ask the workspace owner whether **Create plugins with MCPs** is enabled for your role.
3. Enter **Framing Layout Workbench**, paste the HTTPS MCP URL provided by the operator, and use **OAuth**. Follow the on-screen review and sign-in flow. Sign in at your organization’s provider. Share no password in chat.
4. Select the plugin in a new web chat and ask: “List the pilot drawings, inspect Cedar Studio sheet A-101, verify the theoretical measurements, and open the blueprint viewer.” Check tool calls, sizing, overlays and readouts. For a workspace deployment, use the admin’s workspace-only publishing controls. Skip public directory submission.
5. On your iPhone and then your iPad, switch to the same workspace and look for the already-connected plugin. If it is absent, use the verified **web** experience. If it appears, repeat the same test and record the app version, plan and which steps actually work. Do not upload real drawings until the supported deployment, data access and review are confirmed.

[Connect and test a plugin](https://developers.openai.com/plugins/deploy/connect-chatgpt) · [MCP authentication](https://developers.openai.com/plugins/build/auth) · [Workspace publishing permissions](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

## Operator notes

Local launch: `uv sync --locked`, then `uv run python -m workbench.mcp_server`. The local MCP endpoint is `http://127.0.0.1:8769/mcp`. Launch the existing web intake with `uv run ./run.sh` on the same computer. They can share the same `WORKBENCH_DATA` directory. To run the embedded viewer browser harness, use `PYTHONPATH=. uv run python tests/mcp_viewer_browser.py` with Chromium installed.

For a remote single-user pilot, configure an authorization server supporting the OpenAI-documented registration and redirect rules, consent, S256 PKCE, and access tokens with the resource audience and `blueprints:read` scope. The server expects RS256 JWT access tokens and one allowed subject and client ID. Set `WORKBENCH_MCP_ISSUER`, `WORKBENCH_MCP_JWKS_URL`, `WORKBENCH_MCP_RESOURCE` (external HTTPS URL ending in `/mcp`), `WORKBENCH_MCP_SUBJECT`, and `WORKBENCH_MCP_CLIENT_ID`. Run `uv run python -m workbench.mcp_server --oauth` after provider setup. Explicitly pass `--project PROJECT_ID` only for approved projects. Use an HTTPS reverse proxy for the MCP route and protected-resource discovery. Keep the PDF intake and storage behind the local or private network boundary. Use an encrypted, persistent volume and keep access logs free of credentials and evidence. A Secure MCP Tunnel uses a Platform runtime key for tunnel transport and requires separately verified organization access and terms. This proof provisions neither a tunnel nor an API credential.

[Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) · [MCP Apps UI](https://developers.openai.com/plugins/build/chatgpt-ui)
