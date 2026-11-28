# Kealex 2.0 planning changelog

## R0 — 2026-11-25
Added baseline, architecture, roadmap, backlog, blockers, compatibility, service/API/dependency/domain maps, engineering standards, migration plan, release checklist and inspection evidence. No application code, migration, configuration, runtime, database, provider or deployment changed. Gate 0 remains blocked pending isolated test infrastructure and complete ownership inventory.

## Upload cleanup recovery - 2026-11-27
`svc-arquivos` now persists a tombstone and `upload_cleanup_failed` if metadata commit and subsequent byte cleanup both fail, returning 503 with a recovery ID when persistence succeeds. Retrying with the same owner, idempotency key, content, name and process cleans the orphan, records `upload_cleanup_recovered`, and proceeds with a fresh upload. The full isolated service suite passed 35/35 on SQLite and temporary storage, including injected transient commit and filesystem failures. If tombstone persistence also fails, the response has no recovery ID and operator intervention is still required. Real clamd, MySQL, gateway, durable storage and retention remain unverified; R0/R1 remain open.

## Download integrity verification - 2026-11-27
`svc-arquivos` now recomputes stored size and SHA-256 before serving files that have metadata. Mismatches or read errors record `download_integrity_failed`, return HTTP 503, and withhold bytes. Legacy files without metadata retain their existing owner-scoped behavior. The complete isolated service suite passed 36/36 using SQLite and temporary storage, including a tampered-bytes regression. Verification reads the whole file before response; measure latency/I/O near the 100 MiB limit in isolated runtime. A storage mutation between verification and `FileResponse` open remains a TOCTOU limitation. No real clamd, MySQL, gateway, shared database, migration or deployment was used; R0/R1 remain open.
