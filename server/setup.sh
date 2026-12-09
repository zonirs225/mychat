#!/usr/bin/env bash
# =====================================================================
#  Подготовка сервера: секреты, ключи, конфиги из шаблонов.
#  Запуск:   cd server && bash setup.sh
#  Повторный запуск безопасен: секреты не перезаписываются,
#  конфиги в config/ пересобираются из шаблонов и ../config.env.
# =====================================================================
set -euo pipefail
cd "$(dirname "$0")"
SERVER_DIR="$(pwd)"
REPO_DIR="$(cd .. && pwd)"

SYNAPSE_IMAGE="ghcr.io/element-hq/synapse:v1.167.0"
MAS_IMAGE="ghcr.io/element-hq/matrix-authentication-service:1.31.0"
SYNAPSE_UID=991

say()  { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[!]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[x]\033[0m %s\n' "$*" >&2; exit 1; }

# --- 0. Проверки --------------------------------------------------------
[ "$(id -u)" -eq 0 ] || die "Запустите от root (sudo bash setup.sh)"
command -v docker >/dev/null || die "Docker не установлен: https://docs.docker.com/engine/install/"
docker compose version >/dev/null 2>&1 || die "Нужен плагин docker compose v2"
command -v perl >/dev/null || die "Нужен perl (apt install perl)"
[ -f "$REPO_DIR/config.env" ] || die "Не найден $REPO_DIR/config.env"

set -a
# shellcheck disable=SC1091
source "$REPO_DIR/config.env"
set +a

for v in APP_NAME DOMAIN MATRIX_HOST AUTH_HOST WEB_HOST RTC_HOST PUSH_HOST ACME_EMAIL; do
  [ -n "${!v:-}" ] || die "В config.env не задано $v"
done
if [ "$DOMAIN" = "example.ru" ]; then
  die "Сначала впишите свой домен в config.env (сейчас там example.ru)"
fi

rand() { head -c 4096 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9' | head -c "${1:-48}"; }

mkdir -p secrets data/synapse data/postgres data/caddy data/caddy-config data/ntfy
chmod 700 secrets

# --- 1. Секреты ----------------------------------------------------------
if [ ! -s secrets/secrets.env ]; then
  say "Генерирую секреты (secrets/secrets.env)"
  umask 077
  cat > secrets/secrets.env <<EOF
POSTGRES_PASSWORD=$(rand 40)
SYNAPSE_MACAROON_SECRET=$(rand 64)
SYNAPSE_FORM_SECRET=$(rand 64)
MAS_SYNAPSE_SECRET=$(rand 64)
LIVEKIT_SECRET=$(rand 64)
LK_AS_TOKEN=$(rand 64)
LK_HS_TOKEN=$(rand 64)
EOF
  umask 022
fi
set -a
# shellcheck disable=SC1091
source secrets/secrets.env
set +a
printf 'POSTGRES_PASSWORD=%s\n' "$POSTGRES_PASSWORD" > secrets/postgres.env
chmod 600 secrets/postgres.env

# --- 2. Ключ подписи Synapse ---------------------------------------------
if [ ! -s data/synapse/signing.key ]; then
  say "Генерирую ключ подписи Synapse"
  docker run --rm --entrypoint python "$SYNAPSE_IMAGE" \
    -m synapse._scripts.generate_signing_key > data/synapse/signing.key
  [ -s data/synapse/signing.key ] || die "Не удалось создать signing.key"
fi

# --- 3. Ключи MAS --------------------------------------------------------
if [ ! -s secrets/mas-secrets.yaml ]; then
  say "Генерирую ключи MAS"
  tmp="$(mktemp)"
  docker run --rm "$MAS_IMAGE" config generate > "$tmp" 2>/dev/null
  # Берём только блок верхнего уровня "secrets:" из сгенерированного конфига
  awk '/^secrets:/{f=1; print; next} f && /^[^[:space:]#-]/{f=0} f' "$tmp" > secrets/mas-secrets.yaml
  rm -f "$tmp"
  grep -q 'encryption' secrets/mas-secrets.yaml || die "Не удалось извлечь ключи MAS"
  chmod 600 secrets/mas-secrets.yaml
fi

# --- 4. Вычисляемые значения ---------------------------------------------
if [ -n "${PUBLIC_IP:-}" ]; then
  export LIVEKIT_IP_LINE="node_ip: \"$PUBLIC_IP\""
else
  export LIVEKIT_IP_LINE="use_external_ip: true"
fi

# --- 5. Рендер шаблонов ---------------------------------------------------
render() { # src dst
  mkdir -p "$(dirname "$2")"
  perl -pe 's/\$\{([A-Z][A-Z0-9_]*)\}/exists $ENV{$1} ? $ENV{$1} : die("Не задана переменная $1 в $ARGV\n")/ge' "$1" > "$2"
}

say "Собираю конфиги в config/"
rm -rf config
mkdir -p config
chmod 755 config

render templates/synapse/homeserver.yaml             config/synapse/homeserver.yaml
render templates/rtc/lk-jwt-service-registration.yaml config/synapse/lk-jwt-service-registration.yaml
render templates/rtc/lk-jwt-service-registration.yaml config/rtc/lk-jwt-service-registration.yaml
render templates/rtc/livekit.yaml                    config/rtc/livekit.yaml
printf '%s' "$LIVEKIT_SECRET" > config/rtc/livekit_secret
render templates/mas/config.yaml                     config/mas/config.yaml
cp secrets/mas-secrets.yaml                          config/mas/secrets.yaml
render templates/element-web/config.json             config/element-web/config.json
render templates/caddy/Caddyfile                     config/caddy/Caddyfile
if [ "${SERVE_APEX_WELLKNOWN:-true}" = "true" ]; then
  render templates/caddy/Caddyfile.apex config/caddy/Caddyfile.apex
  cat config/caddy/Caddyfile.apex >> config/caddy/Caddyfile
  rm config/caddy/Caddyfile.apex
fi
render templates/caddy/well-known/matrix/client      config/caddy/well-known/matrix/client

# Брендинг для веба и OAuth (логотип, условия, политика)
mkdir -p config/brand
if [ -f "$REPO_DIR/branding/icon.png" ]; then
  cp "$REPO_DIR/branding/icon.png" config/brand/logo.png
fi
for page in terms privacy; do
  render "templates/brand/$page.html" "config/brand/$page.html"
done

# --- 6. Права доступа ----------------------------------------------------
# Synapse работает внутри контейнера от UID 991
chown -R "$SYNAPSE_UID:$SYNAPSE_UID" config/synapse data/synapse
chmod 700 config/synapse data/synapse
chmod 600 config/synapse/*
# MAS, lk-jwt-service и LiveKit работают от непривилегированных пользователей:
# файлы читаемы внутри контейнера, а снаружи закрыты правами на каталог server/.
chmod -R a+rX config/mas config/rtc config/element-web config/caddy config/brand
chmod 711 "$SERVER_DIR"

# --- 7. .env для docker compose ------------------------------------------
cat > .env <<EOF
# Создаётся setup.sh из ../config.env — не редактируйте вручную
DOMAIN=$DOMAIN
RTC_HOST=$RTC_HOST
PUSH_HOST=$PUSH_HOST
EOF

say "Готово."
cat <<EOF

Проверьте DNS — A-записи должны указывать на IP этого сервера:
  $( [ "${SERVE_APEX_WELLKNOWN:-true}" = "true" ] && echo "$DOMAIN " )$MATRIX_HOST $AUTH_HOST $WEB_HOST $RTC_HOST $PUSH_HOST

Откройте порты: 80/tcp, 443/tcp, 443/udp, 7881/tcp, 50100-50200/udp

Запуск:            docker compose up -d
Первый админ:      bash scripts/adduser.sh admin --admin
Приглашение:       bash scripts/invite.sh
Веб-версия:        https://$WEB_HOST
EOF
