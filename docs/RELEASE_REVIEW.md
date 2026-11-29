# Release review

## Official routes

OpenAI documents locally hosted open-source clients with dynamic registration and an individually authorized ChatGPT plan grant. The implementation keeps the official browser login and loopback callback on the same computer. It uses authorization code with PKCE, state and nonce, verifies the ID token, requires the subscription permission separately, and uses only the plan token for model discovery and streaming Responses requests with API response storage disabled. The current client is Unix-oriented, tested on Linux, and requires Linux, macOS, or WSL for the included launcher. Account eligibility and actual supported model capabilities require a live grant. Plan sharing may consume available credits if account settings allow it. This app performs no API credit purchase or separately billed fallback.

[OpenAI open-source integration](https://developers.openai.com/siwc/token-sharing-open-source) · [Registration](https://developers.openai.com/siwc/token-sharing-open-source/sign-in) · [Model and inference transport](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)

## iPhone and iPad

The recommended release architecture keeps the standalone application and plan authorization on the operator's computer. For Plus on iPhone and iPad, export selected page images from Workbench and attach them to a ChatGPT conversation. This is a limited manual fallback. It cannot access the project store or execute the autonomous tool workflow.

For full mobile access in a browser, a future companion could reach an authenticated private Workbench backend from Safari. That requires secure hosting or a private network connection, user authentication, and testing on both devices. If inference is offered from a remotely hosted app, confirm the supported OpenAI route separately. Do not expose the current local web application to a network because it relies on the local trust boundary.

An optional workspace-only MCP pilot is included. Official custom MCP setup is web-only, full custom MCP is documented for eligible Business and Enterprise/Edu accounts, and there is no documented custom installation path on personal Plus. End-to-end native iPhone/iPad plugin operation remains unverified. See [private pilot setup](PRIVATE_CHATGPT_PILOT.md).

## Prepared release boundary

Source was copied from tracked generic application files into a separate root commit. The candidate contains no company branding, prior private Git history, credentials, real drawings, databases, logs, local configuration, screenshots, or dependency binaries. Fictional drawing generators are included. The commit and archive are review artifacts. Public publication still requires explicit approval of the destination and exact commit.

[Dependency licenses](DEPENDENCY_LICENSES.md) · [Live acceptance](LIVE_ACCEPTANCE.md)
