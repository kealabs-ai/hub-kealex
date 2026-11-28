# Baseline and audit findings

Evidence: frontend docs/auditoria-jornada-juridica/01-resumo-executivo.md, 07-seguranca-e-lgpd.md and 12-roteiro-implementacao.md (audit dated 2026-11-25). Backend commit 15f032e; initial Git status was clean.

## Confirmed
- Python 3.12 containers; inspected services pin FastAPI 0.111.0, SQLAlchemy 2.0.30 and PyMySQL.
- Compose declares central API, auth, users, offices, clients, activities, billing, settings, documents, files, integrations, worker and RabbitMQ. Actual running state is unknown.
- Gateway routes /v1/lex/arquivos to svc-arquivos and analysis/Google routes to svc-documentos. Dedicated process/client routes exist; complete route/fallback ownership remains to inventory.
- Existing documentos metadata CRUD exists in svc-documentos and central app over shared MySQL. Upload bytes are separate.
- svc-arquivos stores bytes under opaque UUID paths in a private named volume; JWT tenant/user claims and active tenant are checked. An existing test covers same-owner retrieval and cross-tenant denial.
- File service lacks metadata linking/listing and a uniform audit trail; existing test does not establish resource ACL, content validation or isolated DB configuration.

## Audit conclusions
Legal journey remains partial: no internal case without CNJ, complete attendance/contract/petition/protocol lifecycle. Frontend document screen can register URL metadata without uploading bytes. Logging, client-login association, tenant authorization coverage, AI data governance and payment-card handling require remediation/validation. These are static findings, not confirmed incidents or compliance conclusions.

No production DB, credentials, provider, personal data or runtime container state was inspected. Compose declarations do not prove that services are currently running.
