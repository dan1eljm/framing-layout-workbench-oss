# Framing Layout Workbench
The original source in this candidate is prepared for release under [AGPL-3.0-only](LICENSE). See the [release review](docs/RELEASE_REVIEW.md).

A local drawing workspace and fictional framing-layout trainer for Local workspace. Import architectural PDFs, inspect their evidence, and practice a bilingual control-first sequence in Cedar Studio.

**Readiness:** local development and synthetic practice. Field release is locked. An official local ChatGPT integration is implemented and awaits real account authorization and acceptance testing.

## Run

Install Python 3.12 and [uv](https://docs.astral.sh/uv/). On macOS, Linux, or Windows with WSL, run:

```bash
uv sync --locked
uv run ./run.sh
```

Open **http://127.0.0.1:8765** on the machine running the server. The PDF viewer and practice mode run without credentials. Optional live analysis requires a verified ChatGPT plan grant. Optional Tesseract adds raw English OCR for scanned regions without native text. Linux is the verified platform.

Use **Continue layout** for Cedar Studio. Switch to **Instructions** for a focused crop, choose **Español** for crew instructions, and record a fictional observation. In **Inspection**, run the staged mock, open positioned text or vector paths, and export an audit. Use **New project** to import originals and inspect company drawings locally. Company projects can display an unapproved draft from the optional local operator workflow. Field completion remains locked.

## Storage and offline

The default data directory is `.workbench`, configurable with `WORKBENCH_DATA`. Set optional variables from [.env.example](.env.example) in the shell. The browser keeps an offline copy of cached Cedar Studio practice and prior practice progress after a first successful visit. Offline practice is read-only. Uploaded company documents and their evidence require the local process. The app uses the operating system account for local access.

Compatible browsers can install the shell using their install or add-to-home-screen action. The loopback server cannot be reached from a separate phone or tablet. Responsive verification used representative viewport sizes in Chromium. A shared mobile deployment would require approved hosting, authenticated roles, secure transport and device testing.

Save originals using **Original PDF** and export project JSON from **Inspection**. To back up or restore the whole workspace, stop the server first. Use a fresh destination and keep copies in authorized encrypted storage:

```bash
uv run python -m workbench.backup backup /path/to/new-workbench-backup
WORKBENCH_DATA=/path/to/new-restored-workspace uv run python -m workbench.backup restore /path/to/new-workbench-backup
```

## Troubleshooting and verification

- If the port is occupied, run `WORKBENCH_PORT=8766 uv run ./run.sh` and reopen the matching address.
- If upload fails, verify that the PDF is readable and unencrypted, with at most 1,500 pages and 80 MiB. Try a smaller set if extraction exceeds worker limits. Search currently covers up to 50 pages per file.
- If OCR fails, install Tesseract with the English language pack. OCR is unverified evidence.
- To reset the cached practice snapshot, clear site data for the loopback origin. SQLite progress remains until explicitly undone.
- To check contracts and service boundaries, run `uv run python -m unittest discover -s tests -v`. With a freshly launched test workspace and Chromium installed, run `uv run python tests/browser_check.py`. Set `WORKBENCH_CHROMIUM` if the browser executable differs.

[Architecture and data](docs/ARCHITECTURE.md) · [Security boundary](docs/SECURITY.md)

[Local ChatGPT investigation](docs/LIVE_WORKFLOW.md)

[Private ChatGPT MCP pilot, Plus fallback and setup](docs/PRIVATE_CHATGPT_PILOT.md)

[Dependency licenses](docs/DEPENDENCY_LICENSES.md) · [Live account, usage and blueprint acceptance](docs/LIVE_ACCEPTANCE.md)
