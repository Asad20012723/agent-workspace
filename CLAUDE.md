# Agent workspace

Self-hosted Langflow and LangGraph agents, traced in local Langfuse. See README.md for usage.

## Structure
- `infra/langfuse/`: the official compose file, unmodified, plus our `docker-compose.override.yml`
- `infra/langflow/`: compose file and custom `components/` (copied into the volume, not mounted)
- `src/workspace/`: settings, models, `tracing.py`, chat API and pages
- `src/agents/<name>/graph.py`: LangGraph agents, registered in `langgraph.json`
- `interp/`: "Inside Qwen", a separate uv environment (MLX) that reads Ollama's model files directly. Never write to `~/.ollama`
- `flows/`: exported Langflow flows. `evals/`, `tests/`, `examples/`, `scripts/`
- `docs/`: searched by the sample agent; the evals depend on `docs/workspace.md`

## Commands
Run `make` for the list. Before finishing a change: `make test`; for Langflow or tracing changes also `make test-live`; for agent changes also `make eval` (about a minute on the local model).

## Rules
- Keep GitHub current: after a finished, tested change, update README.md (including its Results table when suites are re-run) and any report, then `make publish m="..."`. The repo is private; don't change that without asking.
- Read the current official docs before changing image tags, env vars or imports. Pin all versions.
- Never print secrets or commit `.env`. The user adds their own API keys. New settings go in `.env.example`.
- Publish ports on 127.0.0.1 only. In use: 3100, 9190, 7870, 8100, 8110, 2124.
- Never run `docker compose down -v` or delete volumes without asking.
- Don't stop, change or share databases with the user's other containers (n8n, Odoo, Postgres).
- No trace data to LangSmith or Langfuse Cloud. Keep product telemetry off.
- Hermes (`~/.hermes`) is the user's own app: ask before changing it. Its traces hold private conversations, so keep them and screenshots of them out of this repo.
- Trace every agent with `traced()` and `run_agent()` from `workspace.tracing`.
- Agents must keep working when Langfuse is down. Tests must not call a real model.
- This Mac has 16 GB of memory: check `make status` before starting more services.
- Ask before running anything that loads a model through MLX (`make inside`, `make test-inside`, `interp/` scripts). It crashed the Mac on 2026-12-26. Stop Docker and other model copies first, and set MLX memory and cache limits.
