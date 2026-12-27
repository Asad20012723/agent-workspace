# Case study: why Hermes used 11,000 tokens per call

26 December 2026. Hermes Agent 0.23.5, `qwen3.5:4b` in Ollama 0.40.19 (MLX), later 0.40.26, Apple M3, 16 GB.

## Answer

About 70% of the prompt is descriptions of 19 tools, sent with every message even when none is used. The first message of a conversation is slow because the model reads all of it. Later messages usually reuse it and are fast, unless the Mac is short of memory and Ollama has discarded it.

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

## Why it sometimes re-reads the prompt after a tool call

**Cause: memory pressure on the Mac.** Before each request, Ollama 0.40.19 checks how much memory is free. When there is too little for the prompt plus a reserve, it discards saved prompts, including the conversation about to continue. The next step then starts from nothing (`matched=0` in Ollama's log, zero reused tokens in Langfuse). Hermes did not change the prompt; the same conversations were reused before and after.

Evidence:

1. **Source code.** `trimHistory` in Ollama's `mlxrunner/retention.go` discards saved prompts when memory is short.
2. **Controlled test.** A 960-token chat continued after another program briefly took memory, in random order:

| Memory taken | Prompt lost |
|---|---|
| none | 0 of 6 |
| 50 MB | 0 of 4 |
| 300 MB | 0 of 4 |
| 600 MB | 2 of 4 |
| 1,200 MB | 6 of 6 |

3. **Real Hermes tool steps.** 16 steps with free memory sampled several times a second: all 8 losses had a low point of 1,105 MB or less, and all 8 reuses had 1,160 MB or more. The threshold depends on prompt size, so it is not a fixed number.

What did not help: pausing Langflow (about 1.5 GB). Docker kept the memory, and 4 of 6 steps were still re-read.

## Fix: Ollama 0.40.26

Two changes since 0.40.19 target this: keeping a chat's restore points ([#20012](https://github.com/ollama/ollama/pull/20012)) and saving inactive conversations to disk ([#19745](https://github.com/ollama/ollama/pull/19745)). Both versions were tested the same way, minutes apart:

| Test | 0.40.19 | 0.40.26 |
|---|---|---|
| Prompt lost at low memory (1.2 to 2.4 GB available) | 10 of 10 | 2 of 10 |
| Prompt lost with normal memory | 0 of 4 | 0 of 4 |
| Real Hermes tool steps re-read, memory not low | 1 of 10 | 0 of 10 |

The first row is the evidence for the fix. It is one back-to-back comparison, old version first, and the old version gave very different results in other runs (see [Every run](#every-run)). So the improvement is likely, but its size is uncertain. The Hermes row is too close to show a difference, because more memory was available than in the earlier 16-step test. Very low memory can still lose the prompt.

After the update, 17 unit tests, 37 live tests and 10 of 10 evals passed.

What predicts a loss is *available* memory, which includes file cache macOS can reclaim, not only free memory. The earlier step 3 figures count free memory only.

## Every run

*Added after review. The first version of this report left out runs C and D, which show the old version often kept the prompt.*

| Run | Ollama | Memory taken | Prompt lost |
|---|---|---|---|
| A | 0.40.19 | 1,200 MB | 6 of 6 |
| B | 0.40.19 | 50, 300, 600 MB | 0 of 4, 0 of 4, 2 of 4 |
| C | 0.40.19 | 1,200 MB | 1 of 6 |
| D | 0.40.19 | 1,200 and 1,800 MB | 0 of 4, 2 of 4 |
| E | 0.40.19 | down to about 1.1 GB available | 10 of 10 |
| F | 0.40.26 | down to about 1.1 GB available | 2 of 10 |

With at least 1,200 MB taken, or memory pushed equally low, 0.40.19 lost 19 of 30. With normal memory, neither version ever lost one (0 of 24). A fixed amount taken is a poor measure, because the memory left over depends on what else is running. Runs E and F therefore aimed for the same amount left. "Lost" means less than half the prompt was reused.

Raw results: [memory tests](raw/ollama-memory-pressure.csv) and [Hermes tool steps](raw/hermes-tool-steps.csv), copied from the original terminal output. Run B's order was not kept.

## Repeat it

`python3 scripts/ollama_memory_test.py --fill-memory` repeats the controlled test. It is a tidied version of the original script with safety limits: it takes at most 2 GB, leaves at least 1.3 GB available, and stops if swap grows. It leaves slightly more memory free than runs E and F did, so expect fewer losses. Only its normal-memory mode has been run since the rewrite.


`make hermes-tokens` lists recent calls with new and reused tokens. `hermes prompt-size` gives the breakdown by toolset.
