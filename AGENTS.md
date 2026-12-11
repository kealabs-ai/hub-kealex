# Kealex backend engineering guide

## Workflow
Read docs/kealex-2.0/IMPLEMENTATION_STATUS.md, docs/kealex-2.0/architecture/SERVICE_CATALOG.md and service-local docs/AGENTS.md before work. Confirm route owner, consumers, tables and tenant rules. Make one narrow vertical change, preserve API compatibility, add focused tests and evidence. Never test against shared/production databases. Record files, migrations, results, risks and next step.

## Standards
- Preserve existing Python/FastAPI/SQLAlchemy/MySQL services and pinned dependencies unless an ADR justifies change.
- Use type hints, PEP 8, explicit transactions, specific errors, timezone-aware timestamps, Decimal for money and environment configuration.
- Separate HTTP, business rules and persistence proportionally; avoid speculative abstractions and broad rewrites.
- Enforce tenant and resource authorization on every read/write/download. Never trust tenant IDs supplied by clients.
- Do not log credentials, JWTs, payment data, document content, PII or raw request/response bodies. Audit minimal actor, tenant, action, resource, timestamp and outcome.
- Use opaque private file keys; validate size, media type and signature. Define malware, retention, deletion and recovery behavior.
- Version database changes as migrations. Do not use create_all() to evolve shared schemas. Plan backfill, verification and rollback before deployment.
- Mock paid providers in tests. No deploy or destructive DB operation in R0.

Python modules/functions/variables use snake_case; classes PascalCase; constants UPPER_SNAKE_CASE. Use English identifiers and Brazilian Portuguese UI text. Mark gates complete only with evidence.

## Kea Agents Team

Use `agents-kea-team/orchestrator/AGENT.md` como ponto lógico de entrada e `agents-kea-team/README.md` como guia. Consulte a base de conhecimento e os AGENTS do serviço específico conforme a demanda. A estrutura define papéis e fluxo, não runtime executável; nunca alegue execução paralela sem suporte efetivo. Preserve as regras deste arquivo e os AGENTS locais.
