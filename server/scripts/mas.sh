#!/usr/bin/env bash
# Запуск mas-cli внутри контейнера MAS с нужными конфигами.
# Пример: bash scripts/mas.sh manage list-admin-users
set -euo pipefail
cd "$(dirname "$0")/.."
exec docker compose exec mas mas-cli \
  --config=/config/config.yaml --config=/config/secrets.yaml "$@"
