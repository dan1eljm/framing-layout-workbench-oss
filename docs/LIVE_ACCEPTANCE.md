# Live acceptance checklist

Use a computer running the released local app and a clean browser profile. Use only fictional drawings for these checks. No OpenAI API key is needed. Do not enter an API key or enable credit purchases.

## Account check

1. Sign in to your existing ChatGPT account on the computer. In **Settings → Usage**, review plan sharing and available limits. Leave credit use and automatic credit purchases off if those controls are available. Stop if you cannot establish the intended billing controls.
2. In the Workbench folder, run `uv run python -m workbench.subscription login`. The official OpenAI browser window opens on the same computer. Select the intended account and workspace, read the permissions, and authorize plan usage. Enter sign-in information only in that browser. Stop on a rejected or identity-only grant.
3. Run `uv run python -m workbench.subscription models`. Save the selected model and effort in a local test record.
4. Run `uv run python -m workbench.subscription probe` once. This sends only a fictional drawing. Check **ChatGPT → Settings → Usage** for the change. If you have access to an API organization, compare the API usage record for the same time. If attribution cannot be established, record **billing unverified**. Stop on quota or ambiguous billing. The application performs no separately billed API fallback or purchase.
5. Before a second session, verify sign-out and reconnection with the same account. A live test should include an expired or revoked grant, expected to fail without fallback.

## Blueprint checks

Use the same local Workbench data folder for preparation, the UI, and analysis.

```sh
PYTHONPATH=. uv run python tests/live_acceptance.py prepare ./fictional-live-check
```

This prints two project IDs. For each, run the following once, replacing PROJECT_ID with the printed identifier and keeping the instruction as written.

```sh
uv run python -m workbench.subscription analyze-set PROJECT_ID --authorized-to-send-drawings-to-openai
```

The analysis sends drawing evidence, excluding the separate grading files. The draft remains local. Grade the results:

```sh
PYTHONPATH=. uv run python tests/live_acceptance.py grade ./fictional-live-check
```

Check exact control lengths, both diagonals, wall faces, source placement and the handling of a structural conflict. Review overlays in Workbench. A machine pass requires a separate human check. Reject any result that silently chooses one conflicting dimension or gives an unverified instruction. Keep the resulting test material out of the repository. Only expand to real plans after you have permission to share them and independent ground truth.

[Official open-source sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in) · [Plan usage and billing controls](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites)
