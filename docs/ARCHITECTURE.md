# Architecture and schema

The optional local analysis transport uses the official OAuth flow and only subscription-authorized inference. The offline viewer and practice workflow have no online dependency. See [local investigation](LIVE_WORKFLOW.md).

## Decision

Python 3.12 runs FastAPI, SQLite and a local PDF library with no application-side online services. A browser shell using plain JavaScript and CSS serves the same UI at desktop, tablet and phone widths. SQLite avoids running a server database. PyMuPDF exposes original PDF metadata, raw shapes, characters and transformed raster images without processing browser PDF scripts. PDF workers have wall-clock limits and Linux resource bounds. Tesseract is optional and runs only on explicit request for a region without native text.

The PDF library is dual-licensed. Confirm compatible licensing before distributing or hosting the app. [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright)

## Boundaries

- `repo.py` and migration 001 hold projects, document metadata, immutable original hashes, job input snapshots, stage checkpoints, practice progress and audit events. Foreign keys scope rows to their project. New files conservatively supersede the existing job and clear dependent practice records. Identical revision and bytes deduplicate.
- `pdf.py` and `pdf_worker.py` return raw page inventory and evidence. PDF user space, unrotated page points, rotated page rectangles, normalized overlay coordinates and fractional physical inches are distinct spaces. The document inventory contains the PDF-to-page and rotation matrices. Client overlays use normalized rotated coordinates. Derived crops are based on the current practice step.
- `domain.py` validates proposal contracts and calculates with fractions. Version 1 represents evidence, reference frame, distance, endpoints and ordered typed steps. Validation checks evidence scope, coordinate ranges, distance consistency and control dependencies. The prototype has no real source review or approval entry point.
- `jobs.py` defines the provider interface and ten checkpointed mock stages. Diagnostic runs are single-project, bounded, loopback work. Stage 9 performs arithmetic checks. Stage 10 returns a closed release gate. The canned demo data is visible immediately and is also used for contract testing.
- `static/` provides the project library, PDF viewer and overlays, bilingual practice, inspection and preferences. Service-worker caches contain the shell and fictional page renders. Company drawings and audit responses have no browser-cache workflow. Practice snapshots include fictional progress and are read-only when the server is unavailable.

## Control references

USACE quality guidance emphasizes locating and carrying forward established survey control and repeatedly checking line and grade. The demo illustrates a rectangular control network, with four side checks and both diagonals independent of the slab edge. These references inform the workflow and supply no tolerance or acceptance rule for Workbench projects. A real release requires documented field control, approved job-specific tolerances, original-source review and superintendent approval. [USACE construction quality guide](https://www.publications.usace.army.mil/Portals/76/Publications/EngineerPamphlets/EP_415-1-261_Vol-01.pdf) · [USACE survey guidance](https://www.mvn.usace.army.mil/Missions/Engineering/Survey-Section/Surveying-Guidelines/)

## Scope before pilot

Implement and verify a grant-specific inference client, context-driven tools and independent semantic review. Extend contracts for subviews, measurement derivations, assembly and face relationships, scope conflicts and alternative hypotheses. Add qualified review and approval records, per-control field checks and tolerance sources, dependency invalidation for field discrepancies and a crew-issued release artifact. Multi-user hosting requires authenticated role enforcement, transport protection, hardening for hostile documents, storage isolation, access logs and explicit deployment authorization.
