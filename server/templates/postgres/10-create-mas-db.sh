#!/bin/sh
# Создаёт вторую базу данных для MAS при первом запуске PostgreSQL.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -c "CREATE DATABASE mas OWNER \"$POSTGRES_USER\";"
