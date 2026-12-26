#!/bin/sh
# Stop briefly, copy every volume to backups/<time>/, then start again. Never deletes anything.
set -e
cd "$(dirname "$0")/.."
umask 077
out="backups/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$out"
image=$(docker compose -f infra/langflow/docker-compose.yml --env-file .env config --images | grep postgres)
trap 'make --no-print-directory up' EXIT
make --no-print-directory stop
for v in $(docker volume ls -q --filter name=agentws-); do
  docker run --rm --network none -v "$v:/v:ro" --entrypoint tar "$image" czf - -C /v . > "$out/$v.tgz"
  gzip -t "$out/$v.tgz"; echo "saved $out/$v.tgz"
done
