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

[Setup](#setup) · [What was tested](#what-was-tested) · [Results](#results) · [Build](#build) · [Monitor](#monitor) · [Test](#test) · [Maintain](#maintain) · [Troubleshooting](#troubleshooting) · [References](#references)

## Setup

Needs Docker, uv, Python 3.11+, Ollama 0.40.26 or later with `qwen3.5:4b` and `nomic-embed-text` (`ollama pull` each), and about 10 GB of free disk.

1. `git clone https://github.com/Asad20012723/agent-workspace.git && cd agent-workspace`
2. `python3 scripts/gen_env.py` creates `.env` with random secrets.
3. Models run locally in Ollama by default (about 4 GB of free memory). To use Claude instead, set `MODEL_PROVIDER=anthropic` and add your `ANTHROPIC_API_KEY` in `.env`.
4. `make setup` installs the packages, starts the containers and adds the starter flows.
5. `make chat` starts the home page and chat at http://localhost:8100.

| URL | What | Login (in `.env`) |
|---|---|---|
| http://localhost:8100 | Home page and chat (`make chat`) | none, local only |
| http://localhost:7870 | Langflow | `LANGFLOW_SUPERUSER`, `LANGFLOW_SUPERUSER_PASSWORD` |
| http://localhost:3100 | Langfuse | `LANGFUSE_INIT_USER_EMAIL`, `LANGFUSE_INIT_USER_PASSWORD` |
| https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2124 | Studio (`make dev`) | your LangSmith account |

Studio's page is hosted by LangChain and talks to the server on your Mac from your browser. LangSmith tracing is off.

## Daily use

`make up`, `make chat`, `make dev`, `make status`, and `make stop` when finished (frees about 4 GB of memory). Run `make` to list every command.

## What was tested

| Tool | What it is | How it connects | What we checked in Langfuse |
|---|---|---|---|
| **LangGraph** | Agents written in Python | Langfuse SDK callback, in `src/workspace/tracing.py` | Model and tool steps, sessions, users, eval scores |
| **Langflow** | Visual flow builder | Built-in Langfuse support, set with environment variables | Usage for 10 test users, flows, failures, separation from other projects |
| **Hermes Agent** | Ready-made personal agent | Official Langfuse plugin | Turns, tool calls, failed calls, secret removal, new and reused tokens |

**What Langfuse helped us find**

- **Langflow:** hidden model "thinking" made a simple question take 23 seconds. Turning it off cut that to 1.4 seconds. [Report](reports/2026-12-26-users-and-regression.md)
- **Hermes:** each call used 11,000 to 12,000 tokens, about 70% of them tool descriptions. With three toolsets the prompt was 57% smaller. [Case study](reports/2026-12-26-hermes-token-diagnosis.md)
- **Hermes and Ollama:** prompts were sometimes re-read after a tool call. Langfuse showed zero reused tokens; further tests traced it to low memory on the Mac. Updating Ollama from 0.40.19 to 0.40.26 cut losses from 10 of 10 to 2 of 10 in a back-to-back test, but the old version varied a lot between runs (19 of 30 overall). [All runs](reports/2026-12-26-hermes-token-diagnosis.md#every-run)

**Limits we found:** Langflow records user IDs, not names. The Hermes plugin does not record tool descriptions and cuts long text at 12,000 characters, so that diagnosis also needed Hermes's and Ollama's own tools.

## Results

Measured on 26 December 2026 on an Apple M3 with 16 GB of memory, using `qwen3.5:4b`.

| Suite | Result | Run it |
|---|---|---|
| Unit tests, no model needed | 73 of 73 | `make test` |
| Live Langflow, Langfuse and Hermes tests | 37 of 37 | `make test-live` |
| Evals, 50 questions: correct answer | 45 of 50 | `make eval` |
| Evals: exactly the right tools | 43 of 50 | |
| Evals: finished within the step limit | 50 of 50 | |
| Traffic from 10 test users | 37 runs, 0 failed | `make simulate` |

The live tests and test traffic were last run before the search, history and session changes of 26 December. The evals ran after them, with `make eval-local`.

**Where the agent is weak:** four of the five wrong answers are multi-step questions, where it guesses a price or stops searching too early. The fifth admitted it had no wifi password, then made one up. [Every answer](reports/raw/eval-2026-12-26.csv)

The badge covers the unit tests, which run on GitHub after every push. The other suites need the running apps and the local model, so they run on the Mac.

### Recorded usage

Recorded on 26 December 2026, almost all of it test traffic:

| Project | Runs | LLM calls | Tool calls | Failed steps | Tokens |
|---|---|---|---|---|---|
| `langgraph` | 58 | 110 | 53 | 0 | 54,020 |
| `langflow` | 104 | 115 | 20 | 10 | 29,552 |
| `hermes` | 14 | 39 | 23 | 3 | 257,064 |

Some failures were deliberate, to check that errors show up. These totals describe different test work, so they are not a speed or quality ranking.

Full reports: [users, features and regression](reports/2026-12-26-users-and-regression.md), [Hermes token diagnosis](reports/2026-12-26-hermes-token-diagnosis.md), and [build and acceptance checks](reports/2026-12-26-build-and-test.md).

![Langfuse dashboard showing usage by user](reports/usage-dashboard.png)

## Build

### Langflow, LangGraph or Hermes?

- **Langflow:** quick prototypes, document Q&A, or flows that non-programmers will edit.
- **LangGraph:** typed state, branching logic, tests and version control.
- **Both:** the "LangGraph Agent" component calls a coded agent from a flow. See `example-langgraph-agent`.
- **Hermes:** a ready-made assistant to use as it is. It is a separate app, not installed by this project. See [Track Hermes Agent](#track-hermes-agent).

### Add an agent

`python3 scripts/new_agent.py my_agent`, then edit `src/agents/my_agent/graph.py`. It is already traced and listed in Studio. To trace an existing graph:

```python
graph = traced(builder.compile(), "my_agent")
result = run_agent(graph, "hello", session_id="s1", user_id="me", tags=["demo"])
```

### Add a flow

Build it in Langflow and give it an endpoint name (flow settings), then run `make flow-export` and commit `flows/`. Call it with `examples/call_langflow.py`.
Custom components live in `infra/langflow/components/`. After changing one, run `./scripts/sync_components.sh` and `docker restart agentws-langflow-langflow-1`.
`python3 scripts/build_starter_flows.py` resets the starter flows, overwriting edits made to them. Run it after switching `MODEL_PROVIDER`.

### Conversations

- **Long chats:** only the newest turns that fit the model's context are sent (`src/workspace/history.py`). Older ones are left out, so the agent forgets them. A single message that can't fit gets a clear error.
- **Users:** memory belongs to a user and session together, so two users with the same `session_id` never share messages. `user_id` is taken on trust. **Before hosting this for other people, add a login and set `user_id` from it.**

## Monitor

### Find a trace

Chat replies link to their trace. Otherwise open Langfuse, pick the `langgraph`, `langflow` or `hermes` project, and filter by session, user or tag.

### See who uses what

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

### Track Hermes Agent

Hermes is a separate app. Its [official Langfuse plugin](https://hermes-agent.nousresearch.com/docs/plugins/langfuse) records each turn, model call, tool call, subagent and error in the `hermes` project.

1. Copy `HERMES_LANGFUSE_PUBLIC_KEY` and `HERMES_LANGFUSE_SECRET_KEY` from `.env` to `~/.hermes/.env`, and add `HERMES_LANGFUSE_BASE_URL=http://localhost:3100`. Do this first: without the URL, the plugin sends to Langfuse Cloud.
2. `hermes plugins install langfuse --enable`
3. `python3 scripts/dashboards.py hermes` creates the **Hermes activity** dashboard. `make usage` lists tokens per conversation and tool calls.

`make hermes-tokens` shows how much of each prompt was new or reused, and marks prompts that were read again. The first call shown for a conversation is never marked. [Case study: why Hermes used 11,000 tokens per call](reports/2026-12-26-hermes-token-diagnosis.md).

Conversation text is stored, with recognizable keys and passwords removed. That filter is not perfect: set `HERMES_LANGFUSE_CAPTURE=metadata` to store no text. Activity while Langfuse is stopped is not recorded. To stop tracking, run `hermes plugins disable langfuse`.

## Test

### Live tests

`make test-users` creates 10 Langflow accounts (logins in `.test-users.json`, never committed), `make simulate` sends traffic from them, and `make test-live` tests the running system (needs `make chat`).
`python3 scripts/test_users.py remove` deletes those accounts and their flows.

### Evals

`make eval` asks 50 questions and saves the scores to the `sample-agent-v2` dataset. `make eval-local` does the same without Langfuse, so Docker can stay off. On a 16 GB Mac, prefer that one.

| Group | Questions | What it checks |
|---|---|---|
| Arithmetic | 8 | Uses the calculator |
| Lookup | 12 | Finds one fact, ignoring outdated rules |
| Multi-step | 12 | Looks up a fact, then calculates |
| Unanswerable | 10 | Says it doesn't know |
| Wrong tool | 8 | Isn't tempted by the wrong tool, or uses none |

It fails if fewer than 80% of answers or tool choices are right, fewer than 95% finish within the step limit, any group gets under 60% of answers right, or any question doesn't run. The questions are in `evals/cases.py`, the pass marks in `evals/scoring.py`, and the documents, about an invented bookshop, in `evals/docs/`. Answers vary a little between runs.

### Ollama memory test

`make memory-test` checks that Ollama reuses saved prompts at normal memory. `python3 scripts/ollama_memory_test.py --fill-memory` also tests low memory. That puts real pressure on the whole Mac, so save your work and stop Docker first.

## Maintain

### Publish changes

```sh
make publish m="What changed"
```

This exports your Langflow flows, runs the unit tests, checks for secrets, then commits and pushes. It stops if a test fails or a secret is found.

### Backups

`make backup` stops the containers briefly, saves every volume to `backups/<time>/`, and starts them again. Keep a copy of `.env` somewhere safe too: the backups can't be decrypted without its keys.

To restore one volume (this replaces its current contents, so back up first), run `make down`, then:

```sh
docker run --rm -i -v VOLUME:/v --entrypoint sh postgres:17 -c 'find /v -mindepth 1 -delete && tar xzf - -C /v' < backups/TIME/VOLUME.tgz
```

### Upgrades

1. `make backup`
2. Langfuse: replace `infra/langfuse/docker-compose.yml` with the file from the new release tag, and update `LANGFUSE_IMAGE_TAG` in `.env` and `.env.example`.
3. Langflow: change the image tag and digest. Check that its Langfuse SDK range supports your Langfuse server.
4. Python: change versions in `pyproject.toml`, then `uv sync`.
5. `make up && make test && make eval`. The eval stops with an error if quality drops below the minimum.

## Troubleshooting

- **The Mac becomes slow or freezes:** it may be out of memory. Run `make stop` and close other large apps. Check with `memory_pressure | tail -1` and `sysctl vm.swapusage`.
- **Free disk keeps falling:** macOS swap is growing because memory is full. `make stop`, unload the model with `ollama stop qwen3.5:4b`, close other apps, and check `make status`.
- **Hermes or another long chat is slow after each step:** the Mac is short of memory, so Ollama drops its saved prompt. Use Ollama 0.40.26 or later, close other apps, use fewer tools (`hermes chat -t file,terminal,web`), and check with `make hermes-tokens`.
- **`/chat` returns 503:** `MODEL_PROVIDER` is `anthropic` but the key is missing. Add it and restart `make chat`.
- **A flow says the API key is missing:** run `make up` after adding it to `.env`.
- **Document Q&A can't embed:** open Ollama and run `ollama pull nomic-embed-text`.
- **"operation not permitted" on a mount:** macOS blocks Docker from Downloads. Components are copied in, not mounted.
- **Studio can't connect:** use Chrome; Safari blocks localhost from hosted pages.
- **Never run `docker compose down -v`.** It deletes your flows and traces.

## References

### Projects used

| Project | Used for |
|---|---|
| [langfuse/langfuse](https://github.com/langfuse/langfuse) | Traces, dashboards and evals; source of the base compose file |
| [langfuse/langfuse-python](https://github.com/langfuse/langfuse-python) | Sending traces and eval scores from Python |
| [langflow-ai/langflow](https://github.com/langflow-ai/langflow) | Visual flow builder |
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) | The coded agent and the Studio server |
| [langchain-ai/langchain](https://github.com/langchain-ai/langchain) | Connecting to Ollama and Claude models |
| [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) | The personal agent we tracked |
| [NousResearch/hermes-official-plugins](https://github.com/NousResearch/hermes-official-plugins/tree/main/langfuse) | Hermes's Langfuse plugin |
| [ollama/ollama](https://github.com/ollama/ollama) | Running the models locally |
| [fastapi/fastapi](https://github.com/fastapi/fastapi) | Chat API |
| [qdrant/qdrant-client](https://github.com/qdrant/qdrant-client) | Document search in Langflow |

Models: [qwen3.5](https://ollama.com/library/qwen3.5) and [nomic-embed-text](https://ollama.com/library/nomic-embed-text).

### Documentation

- **Langfuse setup:** [Docker Compose](https://langfuse.com/self-hosting/deployment/docker-compose), [configuration](https://langfuse.com/self-hosting/configuration), [automatic project creation](https://langfuse.com/self-hosting/administration/headless-initialization), [v3 to v4 upgrade](https://langfuse.com/self-hosting/upgrade/upgrade-guides/upgrade-v3-to-v4), [Python SDK v4 to v5](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v4-to-v5)
- **Langfuse features:** [users](https://langfuse.com/docs/observability/features/users), [dashboards](https://langfuse.com/docs/metrics/features/custom-dashboards), [metrics API](https://langfuse.com/docs/metrics/features/metrics-api), [experiments](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk)
- **Connecting each tool:** [LangGraph](https://langfuse.com/integrations/frameworks/langchain), [Langflow](https://langfuse.com/integrations/no-code/langflow), [Hermes](https://langfuse.com/integrations/other/hermes)
- **LangGraph:** [Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [application structure](https://docs.langchain.com/langsmith/application-structure), [CLI](https://docs.langchain.com/langsmith/cli)

### Research behind the Hermes and Ollama findings

- [ollama #19962](https://github.com/ollama/ollama/issues/19962): a report of saved prompts being discarded too early
- [ollama #20012](https://github.com/ollama/ollama/pull/20012): keeps a chat's restore points unless memory is short
- [ollama #19745](https://github.com/ollama/ollama/pull/19745): saves inactive conversations to disk

## License

[MIT](LICENSE). Langfuse, Langflow and Hermes Agent are separate projects with their own licenses. `infra/langfuse/docker-compose.yml` comes from Langfuse, and the exported flows include Langflow component code.
