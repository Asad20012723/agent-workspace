#!/bin/sh
# Create all three Langfuse projects. Langfuse makes one project per start, so start it once for each.
# Safe to repeat: existing projects and data are kept.
set -e
cd "$(dirname "$0")/.."
dc() { docker compose -f infra/langfuse/docker-compose.yml -f infra/langfuse/docker-compose.override.yml --env-file .env "$@"; }
with_project() (
  set -a; . ./.env
  LANGFUSE_INIT_PROJECT_ID=$1 LANGFUSE_INIT_PROJECT_NAME=$1
  eval "LANGFUSE_INIT_PROJECT_PUBLIC_KEY=\$$2 LANGFUSE_INIT_PROJECT_SECRET_KEY=\$$3"
  dc up -d --wait --wait-timeout 300
)
with_project langflow LANGFLOW_LANGFUSE_PUBLIC_KEY LANGFLOW_LANGFUSE_SECRET_KEY
with_project hermes HERMES_LANGFUSE_PUBLIC_KEY HERMES_LANGFUSE_SECRET_KEY
dc up -d --wait --wait-timeout 300
