# Agent workspace

Build agents visually in Langflow or in Python with LangGraph, and see every run in one self-hosted Langfuse.

Test results: [reports/2026-12-26-build-and-test.md](reports/2026-12-26-build-and-test.md)

## Setup

Needs Docker, uv, Python 3.11+, Ollama with `qwen3.5:4b` and `nomic-embed-text` (`ollama pull` each), and about 10 GB of free disk.

1. `python3 scripts/gen_env.py` creates `.env` with random secrets.
2. Models run locally in Ollama by default (about 4 GB of free memory). To use Claude instead, set `MODEL_PROVIDER=anthropic` and add your `ANTHROPIC_API_KEY` in `.env`.
3. `make setup`

| URL | What | Login (in `.env`) |
|---|---|---|
| http://localhost:8100 | Home page and chat (`make chat`) | none, local only |
| http://localhost:7870 | Langflow | `LANGFLOW_SUPERUSER`, `LANGFLOW_SUPERUSER_PASSWORD` |
| http://localhost:3100 | Langfuse | `LANGFUSE_INIT_USER_EMAIL`, `LANGFUSE_INIT_USER_PASSWORD` |
| https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2124 | Studio (`make dev`) | your LangSmith account |

Studio's page is hosted by LangChain and talks to the server on your Mac from your browser. LangSmith tracing is off.

## Daily use

`make up`, `make chat`, `make dev`, `make status`, and `make stop` when finished (frees about 4 GB of memory). Run `make` to list every command.

## Langflow or LangGraph?

- **Langflow:** quick prototypes, document Q&A, or flows that non-programmers will edit.
- **LangGraph:** typed state, branching logic, tests and version control.
- **Both:** the "LangGraph Agent" component calls a coded agent from a flow. See `example-langgraph-agent`.

## Add an agent

`python3 scripts/new_agent.py my_agent`, then edit `src/agents/my_agent/graph.py`. It is already traced and listed in Studio. To trace an existing graph:

```python
graph = traced(builder.compile(), "my_agent")
result = run_agent(graph, "hello", session_id="s1", user_id="me", tags=["demo"])
```

## Add a flow

Build it in Langflow and give it an endpoint name (flow settings), then run `make flow-export` and commit `flows/`. Call it with `examples/call_langflow.py`.
Custom components live in `infra/langflow/components/`. After changing one, run `./scripts/sync_components.sh` and `docker restart agentws-langflow-langflow-1`.
`python3 scripts/build_starter_flows.py` resets the starter flows, overwriting edits made to them. Run it after switching `MODEL_PROVIDER`.

## Find a trace

Chat replies link to their trace. Otherwise open Langfuse, pick the `langgraph` or `langflow` project, and filter by session, user or tag.

## Evals

`make eval` runs 10 examples and saves `correct_answer`, `correct_tool` and `within_step_limit` to the `sample-agent-basics` dataset.

## Backups

`make backup` stops the containers briefly, saves every volume to `backups/<time>/`, and starts them again. Keep a copy of `.env` somewhere safe too: the backups can't be decrypted without its keys.

To restore one volume (this replaces its current contents, so back up first), run `make down`, then:

```sh
docker run --rm -i -v VOLUME:/v --entrypoint sh postgres:17 -c 'find /v -mindepth 1 -delete && tar xzf - -C /v' < backups/TIME/VOLUME.tgz
```

## Upgrades

1. `make backup`
2. Langfuse: replace `infra/langfuse/docker-compose.yml` with the file from the new release tag, and update `LANGFUSE_IMAGE_TAG` in `.env` and `.env.example`.
3. Langflow: change the image tag and digest. Check that its Langfuse SDK range supports your Langfuse server.
4. Python: change versions in `pyproject.toml`, then `uv sync`.
5. `make up && make test && make eval`

## Troubleshooting

- **Free disk keeps falling:** macOS swap is growing because memory is full. `make stop`, unload the model with `ollama stop qwen3.5:4b`, close other apps, and check `make status`.
- **`/chat` returns 503:** `MODEL_PROVIDER` is `anthropic` but the key is missing. Add it and restart `make chat`.
- **A flow says the API key is missing:** run `make up` after adding it to `.env`.
- **Document Q&A can't embed:** open Ollama and run `ollama pull nomic-embed-text`.
- **"operation not permitted" on a mount:** macOS blocks Docker from Downloads. Components are copied in, not mounted.
- **Studio can't connect:** use Chrome; Safari blocks localhost from hosted pages.
- **Never run `docker compose down -v`.** It deletes your flows and traces.
