# Users, regression and feature tests, 26 December 2026

## Result

| Suite | Result |
|---|---|
| Unit tests (fake model) | 17 of 17 |
| Live Langflow and Langfuse tests | 35 of 35 |
| Evals (local model) | 10 of 10 on all three scores |
| Simulated traffic from 10 accounts | 37 runs, 0 failed, 64 seconds |

The live tests cover the features this workspace uses, through Langflow's API. They do not cover all 253 API operations, the drag-and-drop editor itself, or many users at the same moment.

## Problems found and fixed

| Problem | Effect | Fix |
|---|---|---|
| The model wrote hidden "thinking" before each answer, with no limit | 571 tokens and 23 seconds for "name three primary colours"; one reply ran away and blocked everyone | Local Chat Model component: thinking off, 512-token limit. The same question now takes 1.4 seconds |
| Langfuse marks failed steps, not whole runs | A "failed runs" chart would always show 0 | Count failed steps and failed LLM calls |
| Dashboard tiles overlapped | Numbers were cut off | Use Langfuse's minimum tile height |

## Usage per user

These figures include the tests. Most live tests run as `test_ava`, so that account looks heaviest. "(none)" rows are setup checks and eval wrappers.

```
langflow, last 30 days
user                          runs  LLM calls    input   output   tokens  avg sec  failed LLM
test_ava                        45         53     9656     5554    15210      6.0           3
admin                           16         14     2991     2480     5471      9.1           1
test_ben                         7          7      217     1021     1238      6.2           0
test_dev                         4          5      941      115     1056      1.8           0
test_grace                       3          4      909       80      989      1.8           0
test_jonas                       2          3      880       76      956      2.4           0
test_chloe                       4          4      125       70      195      1.0           0
test_elena                       3          3       95       67      162      1.2           0
test_farid                       2          2       63       46      109      1.2           0
test_isla                        1          1       34       35       69      1.6           0
test_hugo                        1          1       34       31       65      1.5           0
(none)                           1          0        0        0        0      0.1           0

langgraph, last 30 days
user                          runs  LLM calls    input   output   tokens  avg sec  failed LLM
eval                             0         60    25938     3135    29073        0           0
local                            8         15     5302      840     6142      6.4           0
test_ava                         4          7     2945      223     3168      3.9           0
langflow                         3          6     1697      268     1965      4.5           0
test_isla                        1          2      854       44      898      3.2           0
test_elena                       1          2      849       41      890      3.3           0
test_chloe                       1          2      854       34      888      3.0           0
test_grace                       1          2      849       33      882      2.7           0
(none)                          31          0        0        0        0      5.3           0
tester                           1          2        0        0        0      0.0           0
```

![Usage dashboard](usage-dashboard.png)

## Live tests
```
tests_live/test_accounts.py::test_no_key_or_wrong_key_is_refused PASSED
tests_live/test_accounts.py::test_login_works_and_wrong_password_fails PASSED
tests_live/test_accounts.py::test_new_signup_cannot_log_in_until_activated PASSED
tests_live/test_accounts.py::test_all_ten_users_are_active_and_not_admins PASSED
tests_live/test_accounts.py::test_normal_user_cannot_list_users_or_become_admin PASSED
tests_live/test_accounts.py::test_each_user_sees_only_their_own_flows PASSED
tests_live/test_accounts.py::test_user_cannot_read_change_run_or_delete_another_users_flow PASSED
tests_live/test_accounts.py::test_files_are_private PASSED
tests_live/test_accounts.py::test_revoked_api_key_stops_working PASSED
tests_live/test_accounts.py::test_saved_credentials_are_private_and_never_returned PASSED
tests_live/test_features.py::test_flow_create_edit_and_delete PASSED
tests_live/test_features.py::test_project_create_and_delete PASSED
tests_live/test_features.py::test_simple_chat PASSED
tests_live/test_features.py::test_tool_agent_calculates[What is 1234*77?-95018] PASSED
tests_live/test_features.py::test_tool_agent_calculates[What is 144/12?-12] PASSED
tests_live/test_features.py::test_tool_agent_knows_the_date PASSED
tests_live/test_features.py::test_document_answers_show_their_source PASSED
tests_live/test_features.py::test_document_does_not_invent_answers PASSED
tests_live/test_features.py::test_langgraph_agent_component PASSED
tests_live/test_features.py::test_openai_compatible_endpoint PASSED
tests_live/test_features.py::test_streaming_run PASSED
tests_live/test_features.py::test_messages_are_saved_and_private PASSED
tests_live/test_features.py::test_unknown_flow_is_a_clear_error PASSED
tests_live/test_features.py::test_code_check_catches_syntax_errors_and_is_admin_only PASSED
tests_live/test_features.py::test_custom_components_load[local_chat_model.py] PASSED
tests_live/test_features.py::test_custom_components_load[local_vector_search.py] PASSED
tests_live/test_features.py::test_custom_components_load[langgraph_agent.py] PASSED
tests_live/test_regressions.py::test_replies_stay_short_and_fast PASSED
tests_live/test_regressions.py::test_long_answers_stop_at_the_limit PASSED
tests_live/test_regressions.py::test_secret_key_can_encrypt PASSED
tests_live/test_regressions.py::test_exported_flows_match_langflow_and_hold_no_keys PASSED
tests_live/test_regressions.py::test_trace_shows_user_steps_tokens_and_tools PASSED
tests_live/test_regressions.py::test_failed_run_is_visible_as_an_error PASSED
tests_live/test_regressions.py::test_projects_do_not_share_traces PASSED
tests_live/test_regressions.py::test_usage_report_lists_every_user PASSED
============================= 35 passed in 38.47s ==============================
```
## Evals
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
eval seconds: 29
```
