#!/usr/bin/env bash
# Создать пользователя вручную (без приглашения).
#   bash scripts/adduser.sh ivan            — обычный пользователь
#   bash scripts/adduser.sh admin --admin   — администратор
# Пароль будет запрошен интерактивно.
set -euo pipefail
cd "$(dirname "$0")/.."
user="${1:?Укажите имя пользователя: bash scripts/adduser.sh ivan [--admin]}"
shift
read -r -s -p "Пароль для $user: " pass; echo
[ -n "$pass" ] || { echo "Пустой пароль"; exit 1; }
exec bash scripts/mas.sh manage register-user --yes "$user" --password "$pass" "$@"
