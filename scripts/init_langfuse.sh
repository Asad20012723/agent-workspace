#!/bin/sh
# First start only: Langfuse creates one project per start, so start it once for each project.
set -e
cd "$(dirname "$0")/.."
dc() { docker compose -f infra/langfuse/docker-compose.yml -f infra/langfuse/docker-compose.override.yml --env-file .env "$@"; }
( set -a; . ./.env
  LANGFUSE_INIT_PROJECT_ID=langflow LANGFUSE_INIT_PROJECT_NAME=langflow
  LANGFUSE_INIT_PROJECT_PUBLIC_KEY=$LANGFLOW_LANGFUSE_PUBLIC_KEY LANGFUSE_INIT_PROJECT_SECRET_KEY=$LANGFLOW_LANGFUSE_SECRET_KEY
  dc up -d --wait --wait-timeout 300 )
dc up -d --wait --wait-timeout 300
