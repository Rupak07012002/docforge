#!/usr/bin/env bash
# Creates the separate Langfuse and LiteLLM databases inside the same
# Postgres instance used by the docforge app. Runs automatically on first
# container init because it's mounted into /docker-entrypoint-initdb.d/.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE EXTENSION IF NOT EXISTS vector;
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
    SELECT 'CREATE DATABASE ${LANGFUSE_DB:-langfuse}'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${LANGFUSE_DB:-langfuse}')\gexec
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
    SELECT 'CREATE DATABASE ${LITELLM_DB:-litellm}'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${LITELLM_DB:-litellm}')\gexec
EOSQL
