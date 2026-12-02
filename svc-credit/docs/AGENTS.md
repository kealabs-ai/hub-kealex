# svc-credit

Preserve the `/k1/lex/kea-store` API contract, tenant-scoped wallet access, idempotent recharge behavior and shared table schema. Never trust client tenant IDs. Keep Asaas calls mocked in tests. Do not evolve shared tables with `create_all()`; use reviewed versioned migrations. The Hub still processes Asaas recharge webhooks and certificate credit reservations/refunds, so coordinate changes to those consumers.
