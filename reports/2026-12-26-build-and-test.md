# Build and test report, 26 December 2026

## Result

A self-hosted workspace for building agents in Langflow (visual) and LangGraph (Python), with every run traced in one local Langfuse. All 11 acceptance checks passed using the local model `qwen3.5:4b`.

Machine: Apple M3, 16 GB memory, macOS 26.6.2, Docker 28.3.3.

## What was built

| Part | Version | Runs as | Address |
|---|---|---|---|
| Langfuse | 4.105.0 | 6 containers | 127.0.0.1:3100, file storage on 9190 |
| Langflow | 1.14.1 | 2 containers, including its own Postgres | 127.0.0.1:7870 |
| LangGraph agent and chat | LangGraph 1.3.6, FastAPI 0.168.5 | Python process | 127.0.0.1:8100 |
| Studio server | langgraph-cli 0.5.2 | Python process | 127.0.0.1:2124 |
| Models | qwen3.5:4b, nomic-embed-text | Ollama | 127.0.0.1:11434 |

```mermaid
flowchart LR
  You --> Chat[Chat page and API] --> Agent[LangGraph agent]
  You --> Langflow
  Langflow -- LangGraph Agent component --> Chat
  Agent --> Ollama
  Langflow --> Ollama
  Agent -- langgraph project --> Langfuse
  Langflow -- langflow project --> Langfuse
```

## How it was built

1. **Preflight:** checked disk, memory, ports and version compatibility.
2. **Langfuse:** official compose file kept unmodified, with an override for local ports, pinned images, memory limits, health checks and telemetry off. Starting it once per project created both projects without manual steps.
3. **Langflow:** login required, telemetry off, three starter flows, and two custom components (local vector search, LangGraph agent bridge).
4. **LangGraph agent:** typed state, calculator and docs search, a 6-step limit, tool error handling, and one reusable tracing module.
5. **Chat service, evals and tooling:** chat page, 10-example dataset, Makefile, agent scaffolder, backups and docs.

## Problems found and fixed

| Problem | Fix |
|---|---|
| Langflow rejected its secret key (wrong format) | Generate a URL-safe base64 key |
| macOS blocks Docker mounts from Downloads | Copy components into Langflow's volume |
| No Chroma or FAISS in the Langflow image | Custom component using the bundled Qdrant client |
| Free disk fell to 3.1 GB because macOS swap grew | Smaller model context, disk guard, `make stop` |
| One test called the real model after switching provider | Tests now fix the provider and use no key |

## Acceptance checks

| # | Check | Result | When tested |
|---|---|---|---|
| 1 | Containers healthy, login required | Pass | This run |
| 2 | Starter flows run through the API and are traced | Pass | This run |
| 3 | Flows survive removing and recreating the containers | Pass | During the build |
| 4 | Tests pass without a real model | Pass | This run |
| 5 | Real chat answer, trace shows LLM and tool steps | Pass | This run |
| 6 | Agent answers while Langfuse is stopped | Pass | During the build |
| 7 | `langgraph dev` starts and lists the agent | Pass | During the build |
| 8 | Langflow component gets a reply from the agent | Pass | This run |
| 9 | Eval runs 10 examples and saves scores | Pass | This run |
| 10 | Scaffolded agent runs and is traced, then removed | Pass | During the build |
| 11 | No secrets in git or flows, ports on 127.0.0.1 only | Pass | This run |

## Test output

### Unit tests (fake model)
```
tests/test_agent.py::test_calculator PASSED                              [  5%]
tests/test_agent.py::test_calculator_rejects_unsafe_input[__import__('os')] PASSED [ 11%]
tests/test_agent.py::test_calculator_rejects_unsafe_input[9**9**9] PASSED [ 17%]
tests/test_agent.py::test_calculator_rejects_unsafe_input[a+1] PASSED    [ 23%]
tests/test_agent.py::test_calculator_rejects_unsafe_input['x'*9] PASSED  [ 29%]
tests/test_agent.py::test_calculator_rejects_unsafe_input[bad4] PASSED   [ 35%]
tests/test_agent.py::test_search_finds_the_right_file PASSED             [ 41%]
tests/test_agent.py::test_search_ignores_links_outside_docs PASSED       [ 47%]
tests/test_agent.py::test_agent_uses_tool_then_answers PASSED            [ 52%]
tests/test_agent.py::test_tool_errors_go_back_to_the_model PASSED        [ 58%]
tests/test_agent.py::test_step_limit PASSED                              [ 64%]
tests/test_agent.py::test_works_and_warns_when_langfuse_is_down PASSED   [ 70%]
tests/test_agent.py::test_session_memory_resets_step_count PASSED        [ 76%]
tests/test_api.py::test_chat PASSED                                      [ 82%]
tests/test_api.py::test_missing_model_key_is_explained PASSED            [ 88%]
tests/test_api.py::test_validation_health_and_pages PASSED               [ 94%]
tests/test_api.py::test_other_host_names_are_refused PASSED              [100%]
============================== 17 passed in 0.45s ==============================
```
### Login
```
7870/api/v1/flows/ without login: 403
3100/api/public/projects without login: 401
Langfuse (signed in before, after): right password (False, True) | wrong password (False, False)
```
### Starter flows
```
## starter-simple-chat 34 s
 A heron is a large wading bird characterized by its long neck and legs, typically found in wetlands near water.
## starter-tool-agent 8 s
 The result of 1234 × 77 is **95,018**.
## starter-document-qa 16 s
 Bluebill

Sources:
[1] workspace (2).md, part 1: "# Workspace guide The workspace mascot is a heron named Bluebill. Langflow is the visual builder. Use it to sketch an agent quickly by conne..."
trace starter-tool-agent-1798314514 -> ['CHAIN:LangGraph', 'CHAIN:ModelCallLimitMiddleware.after_model', 'CHAIN:ModelCallLimitMiddleware.before_model', 'CHAIN:model', 'CHAIN:tools', 'GENERATION:ChatOllama', 'SPAN:Agent', 'SPAN:Chat Input', 'SPAN:Chat Output', 'SPAN:Ollama', 'SPAN:Starter: Tool agent', 'TOOL:evaluate_expression']
trace starter-simple-chat-1798314514 -> ['CHAIN:ChatPromptTemplate', 'CHAIN:Ollama', 'GENERATION:ChatOllama', 'SPAN:Chat Input', 'SPAN:Chat Output', 'SPAN:Ollama', 'SPAN:Prompt Template', 'SPAN:Starter: Simple chat']
trace starter-document-qa-1798314514 -> ['CHAIN:ChatPromptTemplate', 'SPAN:Chat Input', 'SPAN:Local Vector Search', 'SPAN:Ollama Embeddings', 'SPAN:Prompt Template', 'SPAN:Read File', 'SPAN:Split Text']
traces missing: []
```
The Document Q&A trace was read before its model step arrived. A later check confirmed the step was recorded.

### Chat and Langflow bridge
```
CHAT: The answer is **95,018**. | ['calculator'] | 8 s | trace ['AGENT:sample', 'GENERATION:ChatOllama', 'TOOL:calculator']
CHAT: According to the docs, the recommended backup day is **Friday**. | ['search_docs'] | 6 s | trace ['AGENT:sample', 'GENERATION:ChatOllama', 'TOOL:search_docs']
LANGFLOW -> AGENT: 15 * 15 = 225
```
### Evals
```
correct_answer=1 correct_tool=1 within_step_limit=1 | According to the docs, where are traces stored?
correct_answer=1 correct_tool=1 within_step_limit=1 | According to the docs, which tool is for coded agents?
correct_answer=1 correct_tool=1 within_step_limit=1 | According to the docs, which tool is the visual builder?
correct_answer=1 correct_tool=1 within_step_limit=1 | According to the docs, which day is recommended for backups?
correct_answer=1 correct_tool=1 within_step_limit=1 | What is the name of the workspace mascot?
correct_answer=1 correct_tool=1 within_step_limit=1 | What is 5000 - 1234?
correct_answer=1 correct_tool=1 within_step_limit=1 | Divide 1001 by 7.
correct_answer=1 correct_tool=1 within_step_limit=1 | What is 2 to the power of 16?
correct_answer=1 correct_tool=1 within_step_limit=1 | What is (15 + 27) * 3?
correct_answer=1 correct_tool=1 within_step_limit=1 | What is 1234 * 77?

Completed 10/10
correct_answer: 10/10
correct_tool: 10/10
within_step_limit: 10/10
eval seconds: 63
```
### Containers
```
NAMES                                STATUS                    PORTS
agentws-langflow-langflow-1          Up 20 minutes (healthy)   127.0.0.1:7870->7860/tcp
agentws-langflow-postgres-1          Up 20 minutes (healthy)   5432/tcp
agentws-langfuse-langfuse-web-1      Up 11 minutes (healthy)   127.0.0.1:3100->3000/tcp
agentws-langfuse-langfuse-worker-1   Up 20 minutes (healthy)   3030/tcp
agentws-langfuse-postgres-1          Up 20 minutes (healthy)   5432/tcp
agentws-langfuse-redis-1             Up 20 minutes (healthy)   6379/tcp
agentws-langfuse-clickhouse-1        Up 20 minutes (healthy)   8123/tcp, 9000/tcp, 9009/tcp
agentws-langfuse-minio-1             Up 20 minutes (healthy)   127.0.0.1:9190->9000/tcp
Free disk: 8.2Gi
```
Free disk stayed above 8.3 GB during this run.

## Not tested

- Restoring from a backup (creating one works)
- The hosted Studio page (its local server was tested)
- Claude models with a real API key
- Harder questions: the eval covers simple arithmetic and docs lookups only
