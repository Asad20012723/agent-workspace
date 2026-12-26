#!/bin/sh
# Copy the custom components into Langflow's volume (macOS blocks Docker mounts from Downloads).
set -e
cd "$(dirname "$0")/.."
dc() { docker compose -f infra/langflow/docker-compose.yml --env-file .env "$@"; }
dc create langflow
dc cp infra/langflow/components langflow:/app/langflow/
