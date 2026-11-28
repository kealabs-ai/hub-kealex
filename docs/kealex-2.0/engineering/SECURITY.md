# Security and privacy

Treat legal documents/client data as confidential. Enforce tenant/resource authorization; identifiers are not authorization. Use private storage, opaque keys, size/type/signature validation, malware/quarantine policy, content hash, authorized downloads, retention/deletion and tested recovery. Never log file content, tokens, JWTs, PAN/CVV or raw PII. Audit minimal actor, tenant, action, resource, timestamp and outcome. External AI/provider transfer requires privacy governance. This is not a compliance certification.


## Upload malware scanning (implementation status)

`svc-arquivos` streams staged files to a private ClamAV `clamd` endpoint using INSTREAM and only accepts an explicit clean verdict. Malware is rejected and audited; unavailable or malformed responses fail closed with HTTP 503 and are audited. Staged files are removed in either case; no quarantine copy is retained. `KEALEX_CLAMD_HOST`, port and timeout are environment settings. Keep the daemon on a private network and do not publish its TCP port. Scanner provisioning, signature freshness/stream limits, quarantine/retention and recovery policy, plus security-owner approval remain release gates.

When deletion commits a tombstone but filesystem removal fails, `svc-arquivos` records `delete_cleanup_failed` and returns HTTP 503. Retrying the same owner-scoped delete attempts cleanup again and records `delete_cleanup` on success. The isolated regression covers one transient filesystem error; backup, retention, physical purge and production filesystem recovery still need policy and runtime validation.

Authorized file downloads are returned as attachments with `Cache-Control: private, no-store`, `Pragma: no-cache` and `X-Content-Type-Options: nosniff`. Local service tests assert these headers. Effective proxy/cache behavior remains unverified until the isolated gateway is available.

Document metadata routes in both `svc-documentos` and the central compatibility API set `Cache-Control: private, no-store` and `Pragma: no-cache`. The `svc-documentos` policy also covers document-analysis conversations/content and Google Drive connection/OAuth routes, including credential-bearing completion responses. HTTP integration tests verify authenticated document/conversation lists and the Google connection status; gateway and deployed cache behavior remain unverified.
