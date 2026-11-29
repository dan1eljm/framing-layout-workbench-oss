# Local ChatGPT investigation

Use on the same computer as your browser. The rights holder must confirm eligibility and the intended account must grant plan usage. Review account credit settings before a live test. The app uses only the plan token. It cannot independently verify account billing or whether plan continuation uses account credits.

```bash
uv run python -m workbench.subscription login
uv run python -m workbench.subscription models
uv run python -m workbench.subscription probe
```

Use the same data directory as the UI. The probe sends only a fictional drawing. On the target installation, confirm usage in ChatGPT Settings before expanding. The selection order starts with Astra, then Sol, Terra, and Luna when available in the authorized catalog. The transport requests the documented maximum reasoning tier for these reviewed models. Incompatible or unlisted models cause an error. Model/capability acceptance remains pending until a live request succeeds.

For a trial, upload an authorized set through the project UI. Retrieve its project ID and document IDs from Inspection's audit export. To limit disclosure you can authorize a single page with `analyze PROJECT DOCUMENT PAGE --authorized-to-send-page-to-openai`. For the model to discover sheets across the set independently, use:

```bash
uv run python -m workbench.subscription analyze-set PROJECT --authorized-to-send-drawings-to-openai
```

A three-pass workflow shares a budget of 12 responses and 32 read-only calls. ChatGPT can list pages, inspect renders and overlapping crops, retrieve raw text, vector paths, annotations and OCR, and ask for exact sums and diagonals. It first proposes geometry, then a separate request challenges it using the evidence tools. If the reviewer flags problems, a correction pass investigates and revises. The application checks citations and exact geometry and saves a draft for Inspection and shows a labeled overlay when its source page is unambiguous. Review findings remain visible after correction. For larger sets the bounded run may end before sufficient coverage. Phase results are checkpointed locally. Resuming a partially completed live tool conversation remains unimplemented.

The draft has no field approval action. Existing practice views and crew progress remain separate. A qualified review and release service, revision-aware field verification, and real drawing acceptance testing are pending.

## Acceptance corpus

Run `uv run python tests/synthetic_plans.py /path/to/new-fixtures` to generate two independent cases: cross-sheet framing with fractional offsets, and a structural conflict at the same revision. Keep the ground-truth JSON local and give the model only the PDFs. Compare control lengths, both diagonals, framing face coordinates and conflict flags. Record mismatches, missing evidence, wrong callout associations, revisions and overlay offsets before increasing scope. Then progress through rooms, apartments, complex apartments, floors, buildings and unrelated drawing conventions. No live model results are recorded for this corpus yet.
