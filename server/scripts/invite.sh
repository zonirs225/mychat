#!/usr/bin/env bash
# Выпустить приглашение (токен регистрации).
#   bash scripts/invite.sh          — на 1 человека, действует 7 дней
#   bash scripts/invite.sh 5 30     — на 5 регистраций, действует 30 дней
set -euo pipefail
cd "$(dirname "$0")/.."
uses="${1:-1}"
days="${2:-7}"
set -a; source ../config.env; set +a

token="$(head -c 1024 /dev/urandom | LC_ALL=C tr -dc 'A-HJ-NP-Z2-9' | head -c 10)"
bash scripts/mas.sh manage issue-user-registration-token \
  --token "$token" --usage-limit "$uses" --expires-in "$((days * 86400))" >/dev/null

cat <<EOF

Приглашение создано (регистраций: $uses, срок: $days дн.)

  Код приглашения:  $token

Отправьте человеку:
-----------------------------------------------------------------
Привет! Приглашаю в ${APP_NAME}.
1. Установи приложение (ссылку пришлю отдельно) или открой https://${WEB_HOST}
2. Нажми «Создать аккаунт», придумай имя и пароль.
3. Когда попросят код приглашения, введи: $token
-----------------------------------------------------------------
EOF
