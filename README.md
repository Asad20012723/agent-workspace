# Agent workspace

A self-hosted Langfuse, tested with three different agent tools: **LangGraph**, **Langflow** and **Hermes Agent**. Each one sends its runs to its own Langfuse project, so you can compare usage, follow every step and find problems in one place.

[![tests](https://github.com/Asad20012723/agent-workspace/actions/workflows/tests.yml/badge.svg)](https://github.com/Asad20012723/agent-workspace/actions/workflows/tests.yml)

Everything runs on one Mac, using a local Ollama model by default. Nothing is reachable from other machines.

```mermaid
flowchart LR
  You --> Chat[Chat page and API] --> Agent[LangGraph agent]
  You --> Langflow
  Langflow -- LangGraph Agent component --> Chat
  Agent --> Ollama
  Langflow --> Ollama
  Agent -- langgraph project --> Langfuse
  Langflow -- langflow project --> Langfuse
  You --> Hermes[Hermes Agent, optional]
  Hermes --> Ollama
  Hermes -- hermes project --> Langfuse
```

## Testing Langfuse with three tools

| Tool | What it is | How it connects | What we checked in Langfuse |
|---|---|---|---|
| **LangGraph** | Agents written in Python | Langfuse SDK callback, in `src/workspace/tracing.py` | Model and tool steps, sessions, users, eval scores |
| **Langflow** | Visual flow builder | Built-in Langfuse support, set with environment variables | Usage for 10 test users, flows, failures, separation from other projects |
| **Hermes Agent** | Ready-made personal agent | Official Langfuse plugin | Turns, tool calls, failed calls, secret removal, new and reused tokens |

Recorded on 26 December 2026, almost all of it test traffic:

| Project | Runs | LLM calls | Tool calls | Failed steps | Tokens |
|---|---|---|---|---|---|
| `langgraph` | 58 | 110 | 53 | 0 | 54,020 |
| `langflow` | 104 | 115 | 20 | 10 | 29,552 |
| `hermes` | 14 | 39 | 23 | 3 | 257,064 |

Some failures were deliberate, to check that errors show up. These totals describe different test work, so they are not a speed or quality ranking.

**What Langfuse helped us find**

- **Langflow:** hidden model "thinking" made a simple question take 23 seconds. Turning it off cut that to 1.4 seconds. [Report](reports/2026-12-26-users-and-regression.md)
- **Hermes:** each call used 11,000 to 12,000 tokens, about 70% of them tool descriptions. With three toolsets the prompt was 57% smaller. [Case study](reports/2026-12-26-hermes-token-diagnosis.md)
- **Hermes and Ollama:** prompts were sometimes re-read after a tool call. Langfuse showed zero reused tokens; further tests traced it to low memory on the Mac. Updating Ollama from 0.40.19 to 0.40.26 cut losses at low memory from 10 of 10 to 2 of 10.

**Limits we found:** Langflow records user IDs, not names. The Hermes plugin does not record tool descriptions and cuts long text at 12,000 characters, so that diagnosis also needed Hermes's and Ollama's own tools.

## Results

Measured on 26 December 2026 on an Apple M3 with 16 GB of memory, using `qwen3.5:4b`.

| Suite | Result | Run it |
|---|---|---|
| Unit tests, no model needed | 17 of 17 | `make test` |
| Live Langflow, Langfuse and Hermes tests | 37 of 37 | `make test-live` |
| Inside Qwen, checked against Ollama | 10 of 10 | `make test-inside` |
| Evals: correct answer, correct tool, step limit | 10 of 10 each | `make eval` |
| Traffic from 10 test users | 37 runs, 0 failed | `make simulate` |

The badge covers the unit tests, which run on GitHub after every push. The other suites need the running apps and the local model, so they run on the Mac.

Full reports: [users, features and regression](reports/2026-12-26-users-and-regression.md), [Hermes token diagnosis](reports/2026-12-26-hermes-token-diagnosis.md), and [build and acceptance checks](reports/2026-12-26-build-and-test.md).

![Langfuse dashboard showing usage by user](reports/usage-dashboard.png)

## Setup

Needs Docker, uv, Python 3.11+, Ollama 0.40.26 or later with `qwen3.5:4b` and `nomic-embed-text` (`ollama pull` each), and about 10 GB of free disk.

1. `python3 scripts/gen_env.py` creates `.env` with random secrets.
2. Models run locally in Ollama by default (about 4 GB of free memory). To use Claude instead, set `MODEL_PROVIDER=anthropic` and add your `ANTHROPIC_API_KEY` in `.env`.
3. `make setup`

| URL | What | Login (in `.env`) |
|---|---|---|
| http://localhost:8100 | Home page and chat (`make chat`) | none, local only |
| http://localhost:8110 | Inside Qwen (`make inside`, Apple silicon only) | none, local only |
| http://localhost:7870 | Langflow | `LANGFLOW_SUPERUSER`, `LANGFLOW_SUPERUSER_PASSWORD` |
| http://localhost:3100 | Langfuse | `LANGFUSE_INIT_USER_EMAIL`, `LANGFUSE_INIT_USER_PASSWORD` |
| https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2124 | Studio (`make dev`) | your LangSmith account |

Studio's page is hosted by LangChain and talks to the server on your Mac from your browser. LangSmith tracing is off.

## Daily use

`make up`, `make chat`, `make dev`, `make status`, and `make stop` when finished (frees about 4 GB of memory). Run `make` to list every command.

## Langflow, LangGraph or Hermes?

- **Langflow:** quick prototypes, document Q&A, or flows that non-programmers will edit.
- **LangGraph:** typed state, branching logic, tests and version control.
- **Both:** the "LangGraph Agent" component calls a coded agent from a flow. See `example-langgraph-agent`.
- **Hermes:** a ready-made assistant to use as it is. It is a separate app, not installed by this project. See [Track Hermes Agent](#track-hermes-agent).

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

Chat replies link to their trace. Otherwise open Langfuse, pick the `langgraph`, `langflow` or `hermes` project, and filter by session, user or tag.

## See who uses what

| Question | Where in Langfuse |
|---|---|
| Who uses the most? | **Dashboards > Usage by user**, or `make usage` for readable names |
| What did one person do? | **Users**, then click the user |
| What was said in one conversation? | **Sessions** |
| What happened inside one run? | **Tracing**, then click a run: every step, prompt, tool call, token count and duration |
| What failed? | **Tracing**, search `level:ERROR` |
| What is slow? | **Usage by user > Slowest steps** |

Langflow records user IDs rather than names. Each named tile on the dashboard shows its ID, and `make usage` translates them. `make dashboards` refreshes the dashboards after adding test users.
Cost shows $0 because the local model is free; use tokens to compare people.

## Track Hermes Agent

Hermes is a separate app. Its [official Langfuse plugin](https://hermes-agent.nousresearch.com/docs/plugins/langfuse) records each turn, model call, tool call, subagent and error in the `hermes` project.

1. Copy `HERMES_LANGFUSE_PUBLIC_KEY` and `HERMES_LANGFUSE_SECRET_KEY` from `.env` to `~/.hermes/.env`, and add `HERMES_LANGFUSE_BASE_URL=http://localhost:3100`. Do this first: without the URL, the plugin sends to Langfuse Cloud.
2. `hermes plugins install langfuse --enable`
3. `python3 scripts/dashboards.py hermes` creates the **Hermes activity** dashboard. `make usage` lists tokens per conversation and tool calls.

`make hermes-tokens` shows how much of each prompt was new or reused. [Case study: why Hermes used 11,000 tokens per call](reports/2026-12-26-hermes-token-diagnosis.md).

Conversation text is stored, with recognizable keys and passwords removed. That filter is not perfect: set `HERMES_LANGFUSE_CAPTURE=metadata` to store no text. Activity while Langfuse is stopped is not recorded. To stop tracking, run `hermes plugins disable langfuse`.

## Look inside the model

Langfuse shows what an app sent and received. **Inside Qwen** shows how the model chose each word. Close other large apps first, since it needs about 3.5 GB of free memory, then run `make inside` and open http://localhost:8110.

![Inside Qwen page](reports/inside-qwen.png)

| Section | Question it answers |
|---|---|
| Answer | How sure was it of each word, and what else did it consider? |
| Which words mattered | What happens to the answer if one of your words is blanked out? |
| Layer by layer | What would it have said at each of its 32 layers, and what if one layer is removed? |
| Attention | Where did it look? (8 of 32 layers only) |

It opens the model file Ollama already has, read-only, so nothing extra is downloaded. Confidence matches Ollama's within 5 percentage points in the tests. Each run is saved to the `langgraph` project in Langfuse with the tag `inside-qwen` and a `least_sure_word` score.

Example: asked for the capital of the state containing Dallas, the model's best guess at layer 25 is "Texas", which the question never mentions. "Austin" leads from layer 30.

Limits: this is evidence, not a full explanation of the model. Early layers are mostly unreadable, blanking a word or removing a layer is an artificial change, and confidence is not correctness. It works with `qwen3.5` only, with thinking off, questions up to 400 characters and answers up to 30 word pieces. It uses about 3.5 GB of memory and unloads after 5 minutes idle. It explains questions asked on this page, not past Hermes or Langflow runs.

### Unfinished: Jacobian Lens

**Paused on 26 December 2026. The code has never completed a run, so there are no results yet.**

The [Jacobian Lens](https://github.com/anthropics/jacobian-lens) is Anthropic's method for reading the concepts a model holds at each layer, including ones it hasn't said yet. The aim is to make the early layers on this page easier to read.

- **In place:** `load_lens()`, `concepts()` and `swapper()` in `interp/engine.py`. They are off by default, and the page doesn't use them.
- **Not in this repo:** the 406 MB lens file, `qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt` from [neuronpedia/jacobian-lens](https://huggingface.co/neuronpedia/jacobian-lens) (revision `d1ea7bb`). It goes in `interp/lens/`, which Git ignores.
- **Why it's paused:** the Mac froze and restarted minutes after the first test began. The crash log showed low swap space. The test had no memory limit and is the likely trigger, though that isn't proven.

To continue:

1. Run `make stop`, quit Docker, stop `make inside` and run `ollama stop qwen3.5:4b`.
2. Set MLX limits with `mx.set_memory_limit()` and `mx.set_cache_limit()` before loading the model. By default MLX's limits are higher than is safe on a 16 GB Mac.
3. Try one short question and watch memory. Run Anthropic's published lens tests only if it stays low.

## Live tests

`make test-users` creates 10 Langflow accounts (logins in `.test-users.json`, never committed), `make simulate` sends traffic from them, and `make test-live` tests the running system (needs `make chat`).
`python3 scripts/test_users.py remove` deletes those accounts and their flows.

## Evals

`make eval` runs 10 examples and saves `correct_answer`, `correct_tool` and `within_step_limit` to the `sample-agent-basics` dataset.

## Keep GitHub up to date

```sh
make publish m="What changed"
```

This exports your Langflow flows, runs the unit tests, checks for secrets, then commits and pushes. It stops if a test fails or a secret is found.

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

- **The Mac freezes or restarts:** it probably ran out of memory. Don't run `make inside` or `make test-inside` alongside Docker and other large apps on a 16 GB Mac. Check with `memory_pressure | tail -1` and `sysctl vm.swapusage` first.
- **Free disk keeps falling:** macOS swap is growing because memory is full. `make stop`, unload the model with `ollama stop qwen3.5:4b`, close other apps, and check `make status`.
- **Hermes or another long chat is slow after each step:** the Mac is short of memory, so Ollama drops its saved prompt. Use Ollama 0.40.26 or later, close other apps, use fewer tools (`hermes chat -t file,terminal,web`), and check with `make hermes-tokens`.
- **`/chat` returns 503:** `MODEL_PROVIDER` is `anthropic` but the key is missing. Add it and restart `make chat`.
- **A flow says the API key is missing:** run `make up` after adding it to `.env`.
- **Document Q&A can't embed:** open Ollama and run `ollama pull nomic-embed-text`.
- **"operation not permitted" on a mount:** macOS blocks Docker from Downloads. Components are copied in, not mounted.
- **Studio can't connect:** use Chrome; Safari blocks localhost from hosted pages.
- **Never run `docker compose down -v`.** It deletes your flows and traces.
