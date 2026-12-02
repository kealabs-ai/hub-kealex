# svc-credit

FastAPI owner for the authenticated KeaCredits wallet and recharge routes under `/k1/lex/kea-store`. It uses the existing `carteiras_keacreditos` and `transacoes_keacreditos` tables and the current Asaas PIX recharge contract.

Configure the same database and JWT signing key used by the Hub, plus `KEALEX_ASAAS_BASE_URL` and `KEALEX_ASAAS_API_KEY`. The service deliberately does not run `create_all()`; review and apply `migrations/create_kea_credits.sql` from the repository before using an existing database.

Transition note: the Hub's Asaas webhook and Receita Federal certificate flow still call the legacy credit use case directly. Moving those internal operations behind `svc-credit` is a separate integration step; do not remove the Hub implementation before that work is complete.
