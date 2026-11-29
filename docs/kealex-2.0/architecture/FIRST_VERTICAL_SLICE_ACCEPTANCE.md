# First vertical slice acceptance - proposal for R0 review

## Status

This is a reviewable proposal, not an agreed acceptance contract. Product, security/privacy, legal and database owners must approve or amend it before it can serve as a release gate. It defines the first P0 slice without creating a new CRM entity or advancing to the LegalCase phases.

## Slice

Upload, relate, list and download one real document for an existing client/process using private storage. Reuse `clientes` and existing `processos`; do not duplicate client data or imply that a process has been filed/protocolled. The file bytes remain separate from metadata and a document link.

## Acceptance scenarios

### Authorized upload and retrieval

- Given a synthetic active tenant, a lawyer identity and an existing process/client pair owned by that lawyer, when the lawyer uploads a supported file through the selected isolated gateway profile, the API returns success only after private bytes, storage metadata and the audit event are durable.
- The response returns an opaque file ID, detected media type, byte size and SHA-256. The client creates a document metadata/link record only after confirming that file ID belongs to the same tenant, uploader and selected process.
- The same authorized user can list the document in the correct process context and download it through an authenticated endpoint. Downloaded bytes match the original hash. The public API never returns a local filesystem path or an unauthenticated storage URL.
- Private downloads are attachments with `Cache-Control: private, no-store`, `Pragma: no-cache` and `X-Content-Type-Options: nosniff`; verify at the isolated gateway, not only in the service response.
- Document metadata responses also use `Cache-Control: private, no-store` and `Pragma: no-cache`; verify the headers on the selected gateway profile.
- Document-analysis conversations and their document/message content also remain private and uncached at the service response; verify proxy behavior in the selected gateway profile.

### Negative authorization

- A different tenant cannot list, read, download, link, update or delete the file/metadata; the response reveals no existence or contents.
- A lawyer cannot attach or access a process/client outside their assignment. A client-role token remains denied until a verified login-to-`clientes` association and approved client-portal policy exist.
- A second office member cannot access another uploader's document until office sharing is explicitly approved and covered by policy/tests.

### Input, retry and failure behavior

- Reject unsupported MIME/signature, oversized files, unsafe names, corrupt Office packages and path traversal before reporting success. Malware/quarantine policy must be approved before production acceptance.
- A retry with the same idempotency key and same file/name/process returns the original file; reuse with changed content or association returns a conflict and creates no second success record.
- If bytes are written but metadata/audit persistence fails, the operation fails and leaves no untracked bytes or success metadata. If cleanup cannot complete, the system records a recoverable orphan state and reports failure; it must not silently present the upload as complete.
- Delete is owner-scoped and auditable. Tombstones block later downloads; retention and physical purge follow an approved schedule and are not inferred from logical deletion.

### Privacy and observability

- Logs and telemetry contain no file content, auth token, provider secret or unnecessary personal data. Record actor/tenant, opaque object ID, action, outcome and timestamp only as approved by the audit policy.
- Asaas, Escavador, DataJud, Google Drive and FiscalAPI are mocked in this slice; no paid/live provider call is required.

## Required validation evidence

1. Run focused positive and negative tests for service and central compatibility paths using synthetic users/tenants, isolated MySQL and temporary storage.
2. Rehearse the versioned metadata migration in the disposable MySQL profile, verify exact columns/indexes/counts/hashes and restore the pre-change snapshot. Never use shared or production data.
3. Validate method, path rewrite, bearer handling and response through the selected gateway profile in an isolated runtime. Compose parsing alone is insufficient.
4. Run the frontend upload/list/download flow against that isolated gateway. Confirm retries, invalid files, cross-user/tenant denial and simulated persistence failure.
5. Review sanitized logs and audit records; document malware/quarantine, retention, backup/restore, multi-host storage and office-sharing decisions.

## Required reviewers and current disposition

| Reviewer | Decision needed | Status |
|---|---|---|
| Product | Confirm the slice, supported file types/size and user-facing states | Pending |
| Security/privacy | Approve ACL, audit fields, malware/quarantine, retention and backup/restore | Pending |
| Legal reference | Confirm document/process vocabulary and that statuses do not imply filing/signature | Pending |
| Database owner | Confirm target schema/release order and review migration rehearsal evidence | Pending |
| Operations/deployment owner | Name the active profile and approve isolated gateway validation | Pending |

This proposal does not authorize migration or deployment. Gate 0 and Gate 1 remain open until the required decisions and evidence are recorded.
