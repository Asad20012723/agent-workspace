.DEFAULT_GOAL := help
LANGFUSE = docker compose -f infra/langfuse/docker-compose.yml -f infra/langfuse/docker-compose.override.yml --env-file .env
LANGFLOW = docker compose -f infra/langflow/docker-compose.yml --env-file .env
.PHONY: inside test-inside hermes-tokens publish test-live test-users simulate usage dashboards help setup up stop down status logs dev chat test eval backup flow-export flow-import

help:         ## Show the commands
	@grep -E '^[a-z-]+: *##' $(MAKEFILE_LIST) | sed 's/: *## /	/'
setup:        ## First-time setup: secrets, packages, containers and starter flows
	python3 scripts/gen_env.py
	uv sync
	./scripts/init_langfuse.sh
	@$(MAKE) --no-print-directory up
	python3 scripts/langflow_key.py
	python3 scripts/build_starter_flows.py
up:           ## Start Langfuse and Langflow, and wait until they are healthy
	$(LANGFUSE) up -d --wait --wait-timeout 300
	./scripts/sync_components.sh
	$(LANGFLOW) up -d --wait --wait-timeout 300
stop:         ## Stop the containers (frees memory, keeps everything)
	$(LANGFLOW) stop
	$(LANGFUSE) stop
down:         ## Remove the containers; volumes and data are kept
	$(LANGFLOW) down
	$(LANGFUSE) down
status:       ## Show container health and free disk space
	@docker ps -a --filter name=agentws- --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
	@df -h . | awk 'NR==2{print "Free disk: " $$4}'
logs:         ## Follow the container logs
	@($(LANGFUSE) logs -f --tail 30 & $(LANGFLOW) logs -f --tail 30; wait)
dev:          ## Start the LangGraph server for Studio (port 2124)
	LANGGRAPH_CLI_NO_ANALYTICS=1 uv run langgraph dev --port 2124
chat:         ## Start the chat service and home page (port 8100)
	uv run uvicorn workspace.api:app --host 127.0.0.1 --port 8100
inside:       ## Start the page that shows how Qwen picks each word (port 8110)
	cd interp && uv run uvicorn server:app --host 127.0.0.1 --port 8110
test-inside:  ## Test that page against the real model (needs make inside)
	cd interp && uv run pytest -q test_inside.py
test:         ## Run the tests (no model calls)
	uv run pytest -q
test-live:    ## Test the running Langflow and Langfuse (needs test-users and make chat)
	uv run pytest tests_live -q
test-users:   ## Create 10 Langflow test accounts
	python3 scripts/test_users.py create
simulate:     ## Send traffic from the test accounts
	python3 scripts/simulate_usage.py
usage:        ## Show usage per user
	@python3 scripts/usage_report.py
hermes-tokens: ## Show why Hermes calls are large or slow
	@python3 scripts/hermes_tokens.py
dashboards:   ## Create or refresh the Langfuse usage dashboards
	python3 scripts/dashboards.py
eval:         ## Run the 10-example eval and save scores to Langfuse
	uv run python evals/run.py
backup:       ## Stop briefly and save all volumes to backups/
	./scripts/backup.sh
flow-export:  ## Save Langflow flows to flows/ without keys
	python3 scripts/flows.py export
flow-import:  ## Load flows/ into Langflow
	python3 scripts/flows.py import
publish:      ## Test, check for secrets, commit and push: make publish m="What changed"
	@./scripts/publish.sh "$(m)"
