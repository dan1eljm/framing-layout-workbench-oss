# Local security review

**Update:** The local operator CLI now connects to official OpenAI OAuth and Responses endpoints. Only explicit analysis commands send selected drawing evidence. There is no browser endpoint that uploads a plan to OpenAI. The older no-outbound statement below describes the original offline prototype.

- Launcher binds the IPv4 loopback address and restricts file creation via the process umask. The service rejects other Host values, cross-origin requests with an Origin header, and cross-site mutations. It has no network authentication and trusts the operating-system user and local software.
- Original bytes are isolated by generated project IDs and SHA-256 names. Routes resolve a document against its project before opening it. Originals download as attachments. PDF rendering uses a constrained child process; this is not a complete OS security boundary against parser vulnerabilities.
- Request length, page counts, crop bounds, raster size, evidence page size and worker execution are bounded. PDFs containing text that resembles instructions are treated solely as evidence. No tools execute PDF text. The optional OCR process has its own time limit.
- No credentials, OpenAI endpoints, telemetry, public buckets, fallback payments or external requests exist in the runtime. Project API responses use no-store. The service worker only caches the shell and the built-in practice render.
- Storage and backup files are plain local files. Use appropriate OS access controls and encrypted volumes. Deleting a project removes its active rows and originals. Filesystem snapshots and exported backups may retain copies. Deletion is not forensic erasure.
- Before any network launch, add authenticated users, least-privilege roles, approved transport, protection for backups, dedicated worker sandboxing, per-user limits, security testing and company review. Public-facing app visibility does not require public visibility of project files.
