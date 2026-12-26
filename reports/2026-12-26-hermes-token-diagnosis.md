# Case study: why Hermes used 11,000 tokens per call

26 December 2026. Hermes Agent 0.23.5, `qwen3.5:4b` in Ollama 0.40.19 (MLX), Apple M3, 16 GB.

## Answer

About 70% of the prompt is descriptions of 19 tools, sent with every message even when none is used. The first message of a conversation is slow because the model reads all of it. Later messages usually reuse it and are fast.

## How it was found

1. **Langfuse, usage:** every call had about 11,000 input tokens and 30 to 160 output tokens.
2. **Langfuse, input:** the recorded messages were only about 12,500 characters, too few to explain that. The plugin does not record tool definitions, and it cuts long text at 12,000 characters.
3. **`hermes prompt-size`:** 33,987 bytes of tool definitions and 15,821 bytes of instructions.
4. **Exact counts from the model**, adding one section at a time:

| Part | Tokens | Share |
|---|---|---|
| 19 tool definitions | 8,398 | 70% |
| Identity, guidance and skills list | 2,073 | 17% |
| Session details | 1,526 | 13% |

Largest tools: `delegate_task` 1,011, `skill_manage` 930, `browser_exec` 746, `execute_code` 745, `terminal` 637, `memory` 609. The full prompt measured 12,002 tokens. The first calls that day had about 11,000; what added the difference was not traced.

## All tools compared with three toolsets

Real Hermes messages, figures from Langfuse. "Few tools" is `-t file,terminal,web`. One run each.

| Message | Tools | Prompt | Reused | New | Model time |
|---|---|---|---|---|---|
| First | all | 12,016 | 0 | 12,016 | 38.2 s |
| Follow-up | all | 12,031 | 12,012 | 19 | 2.1 s |
| First | few | 5,206 | 0 | 5,206 | 19.1 s |
| Follow-up | few | 5,221 | 5,202 | 19 | 1.7 s |

Fewer tools cut the prompt by 57% and the first reply's model time by half.

## Not explained

After a tool call, the next step reused the prompt in one of three runs. In the other two, Ollama reported nothing saved and read everything again (23 and 38 seconds). The cause was not found.

## Repeat it

`make hermes-tokens` lists recent calls with new and reused tokens. `hermes prompt-size` gives the breakdown by toolset.
