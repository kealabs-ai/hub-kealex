#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'MESSAGE'
MySQL connectivity check disabled.

The previous helper executed inside a Compose service and used that container's
KEALEX_DATABASE_URL, which could point to a shared or production database. R0
has no verified isolated-MySQL Compose/CI profile yet, so this script refuses
to connect. Follow docs/kealex-2.0/MIGRATION_PLAN.md after an isolated target
and disposable snapshot are available.
MESSAGE

exit 2
