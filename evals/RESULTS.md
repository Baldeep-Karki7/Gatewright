# Eval results

One section per eval run, added by `evals/trajectory/check.py` (newest at the bottom).
Full details of every run: `evals/trajectory/runs/<run>/report.json`.
Write a note under each run by hand: what changed since the run before.

## Run 2026-11-28T22-17-51

**12/15 passed** · 128,447 tokens · 520s (452s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_01_find_then_fix | PASS | 4 | 5,395 | 1,469 | 2.6s | 0× (0s) | 0 |  |
| traj_02_explain_call_chain | PASS | 4 | 5,224 | 1,349 | 2.4s | 0× (0s) | 0 |  |
| traj_03_rename_across_three_files | PASS | 12 | 23,710 | 2,480 | 72.6s | 7× (64s) | 0 |  |
| traj_04_who_imports | PASS | 5 | 6,596 | 1,459 | 2.9s | 0× (0s) | 0 |  |
| traj_05_fix_near_end_of_big_file | PASS | 4 | 5,431 | 1,467 | 2.7s | 0× (0s) | 0 |  |
| traj_06_todo_add_two_functions | PASS | 8 | 16,099 | 2,421 | 25.1s | 4× (20s) | 0 |  |
| traj_07_edit_then_count | PASS | 6 | 8,780 | 1,711 | 15.8s | 3× (12s) | 0 |  |
| traj_08_do_the_todo | PASS | 4 | 5,209 | 1,414 | 2.0s | 0× (0s) | 0 |  |
| traj_09_turn_off_debug | **FAIL** | 1 | 1,105 | 1,051 | 268.9s | 15× (258s) | 0 | test: AssertionError |
| traj_10_delete_function_without_shell | PASS | 4 | 5,346 | 1,449 | 2.5s | 0× (0s) | 0 |  |
| traj_11_rewrite_readme_after_reading | PASS | 4 | 5,006 | 1,356 | 1.5s | 0× (0s) | 0 |  |
| traj_12_change_rate_then_answer | PASS | 4 | 5,951 | 1,642 | 2.3s | 0× (0s) | 0 |  |
| traj_13_look_up_in_big_file | **FAIL** | 4 | 5,669 | 1,562 | 2.8s | 0× (0s) | 0 | answer: \bno\b\|not used\|isn't used\|nowhere\|only (defined\|used) in |
| traj_14_two_bugs_two_files | PASS | 5 | 6,871 | 1,503 | 2.6s | 0× (0s) | 0 |  |
| traj_15_search_with_no_results | **FAIL** | 11 | 22,055 | 2,653 | 112.8s | 12× (98s) | 0 | answer: \bno\b |
| **total** | **12/15** | 80 | 128,447 | 2,653 | 519.6s | 41× (452s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_01_find_then_fix | todo_write → grep → read_file → edit_file → todo_write | grep → read_file → edit_file | PASS |
| traj_02_explain_call_chain | read_file → grep → read_file | read_file → grep → read_file | PASS |
| traj_03_rename_across_three_files | grep → edit_file → edit_file → edit_file | read_file → grep → grep → grep → read_file → read_file → edit_file → edit_file → edit_file → edit_file → edit_file | PASS |
| traj_04_who_imports | grep → read_file → read_file | grep → grep → read_file → read_file | PASS |
| traj_05_fix_near_end_of_big_file | grep → read_file → edit_file | grep → read_file → edit_file | PASS |
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | grep → read_file → read_file → edit_file → read_file → edit_file → read_file | PASS |
| traj_07_edit_then_count | read_file → edit_file → grep | grep → list_dir → read_file → edit_file → read_file | PASS |
| traj_08_do_the_todo | grep → read_file → edit_file | grep → read_file → edit_file | PASS |
| traj_09_turn_off_debug | grep → edit_file | grep | **FAIL** |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | read_file → edit_file → read_file | PASS |
| traj_11_rewrite_readme_after_reading | read_file → read_file → write_file | read_file → read_file → write_file | PASS |
| traj_12_change_rate_then_answer | read_file → edit_file | grep → read_file → edit_file | PASS |
| traj_13_look_up_in_big_file | grep → grep | grep → read_file → grep | **FAIL** |
| traj_14_two_bugs_two_files | read_file → edit_file → read_file → edit_file | read_file → read_file → edit_file → edit_file | PASS |
| traj_15_search_with_no_results | grep → read_file | grep → grep → grep → grep → grep → grep → grep → grep → grep → grep → grep | **FAIL** |
## Run nemotron_eval

**5/10 passed** (5 passed, 0 failed, 5 aborted) · 87,862 tokens · 144s (33s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_01_find_then_fix | PASS | 7 | 14,935 | 2,457 | 25.7s | 0× (0s) | 1 |  |
| traj_02_explain_call_chain | PASS | 3 | 5,614 | 1,924 | 7.4s | 0× (0s) | 0 |  |
| traj_03_rename_across_three_files | PASS | 10 | 24,798 | 3,027 | 26.1s | 0× (0s) | 0 |  |
| traj_04_who_imports | PASS | 3 | 5,723 | 2,006 | 11.0s | 0× (0s) | 0 |  |
| traj_05_fix_near_end_of_big_file | PASS | 5 | 18,212 | 4,772 | 13.4s | 0× (0s) | 0 |  |
| traj_06_todo_add_two_functions | *ABORTED* | 8 | 18,580 | 2,749 | 31.1s | 6× (7s) | 0 | aborted: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free mo |
| traj_07_edit_then_count | *ABORTED* | 0 | 0 | 0 | 7.3s | 5× (7s) | 0 | aborted: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free mo |
| traj_08_do_the_todo | *ABORTED* | 0 | 0 | 0 | 6.9s | 5× (6s) | 0 | aborted: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free mo |
| traj_09_turn_off_debug | *ABORTED* | 0 | 0 | 0 | 7.2s | 5× (6s) | 0 | aborted: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free mo |
| traj_10_delete_function_without_shell | *ABORTED* | 0 | 0 | 0 | 7.4s | 5× (7s) | 0 | aborted: RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free mo |
| **total** | **5/10** | 36 | 87,862 | 4,772 | 143.6s | 26× (33s) | 1 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_01_find_then_fix | todo_write → grep → read_file → edit_file → todo_write | grep → read_file → todo_write → edit_file → run_shell → todo_write | PASS |
| traj_02_explain_call_chain | read_file → grep → read_file | read_file → read_file | PASS |
| traj_03_rename_across_three_files | grep → edit_file → edit_file → edit_file | read_file → grep → read_file → read_file → edit_file → edit_file → edit_file → edit_file → edit_file → grep → read_file → read_file → read_file | PASS |
| traj_04_who_imports | grep → read_file → read_file | grep → read_file → read_file | PASS |
| traj_05_fix_near_end_of_big_file | grep → read_file → edit_file | read_file → grep → read_file → edit_file | PASS |
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | todo_write → read_file → todo_write → edit_file → todo_write → edit_file → todo_write → read_file | *ABORTED* |
| traj_07_edit_then_count | read_file → edit_file → grep | (no tool calls) | *ABORTED* |
| traj_08_do_the_todo | grep → read_file → edit_file | (no tool calls) | *ABORTED* |
| traj_09_turn_off_debug | grep → edit_file | (no tool calls) | *ABORTED* |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | (no tool calls) | *ABORTED* |
## Run gpt-oss-120b_evals

**14/15 passed** (14 passed, 1 failed, 0 aborted) · 154,247 tokens · 2810s (224s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_01_find_then_fix | PASS | 4 | 4,812 | 1,285 | 2.6s | 0× (0s) | 0 |  |
| traj_02_explain_call_chain | PASS | 4 | 4,511 | 1,190 | 2.6s | 0× (0s) | 0 |  |
| traj_03_rename_across_three_files | PASS | 15 | 24,339 | 2,187 | 77.8s | 6× (67s) | 1 |  |
| traj_04_who_imports | PASS | 8 | 10,274 | 1,537 | 15.7s | 2× (8s) | 0 |  |
| traj_05_fix_near_end_of_big_file | PASS | 7 | 15,104 | 3,390 | 64.3s | 4× (59s) | 0 |  |
| traj_06_todo_add_two_functions | PASS | 12 | 19,533 | 2,124 | 51.3s | 7× (43s) | 0 |  |
| traj_07_edit_then_count | PASS | 5 | 6,063 | 1,371 | 4.2s | 0× (0s) | 0 |  |
| traj_08_do_the_todo | PASS | 3 | 3,419 | 1,173 | 2.0s | 0× (0s) | 0 |  |
| traj_09_turn_off_debug | PASS | 5 | 5,786 | 1,244 | 3.1s | 0× (0s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 8 | 10,495 | 1,627 | 2513.4s | 0× (0s) | 0 |  |
| traj_11_rewrite_readme_after_reading | PASS | 5 | 5,945 | 1,372 | 3.8s | 0× (0s) | 0 |  |
| traj_12_change_rate_then_answer | PASS | 5 | 5,950 | 1,321 | 4.9s | 0× (0s) | 1 |  |
| traj_13_look_up_in_big_file | **FAIL** | 7 | 16,354 | 2,741 | 36.3s | 5× (30s) | 1 | answer: \bno\b\|not used\|isn't used\|nowhere\|only (defined\|used) in |
| traj_14_two_bugs_two_files | PASS | 8 | 11,171 | 1,682 | 18.9s | 1× (14s) | 1 |  |
| traj_15_search_with_no_results | PASS | 8 | 10,491 | 1,475 | 8.9s | 2× (3s) | 0 |  |
| **total** | **14/15** | 104 | 154,247 | 3,390 | 2810.0s | 27× (224s) | 4 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_01_find_then_fix | todo_write → grep → read_file → edit_file → todo_write | grep → read_file → edit_file | PASS |
| traj_02_explain_call_chain | read_file → grep → read_file | list_dir → read_file → read_file | PASS |
| traj_03_rename_across_three_files | grep → edit_file → edit_file → edit_file | list_dir → list_dir → read_file → edit_file → grep → read_file → edit_file → edit_file → read_file → edit_file → edit_file → grep → read_file → run_shell | PASS |
| traj_04_who_imports | grep → read_file → read_file | list_dir → list_dir → read_file → read_file → read_file → read_file → grep | PASS |
| traj_05_fix_near_end_of_big_file | grep → read_file → edit_file | list_dir → list_dir → read_file → read_file → read_file → edit_file | PASS |
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | list_dir → read_file → todo_write → edit_file → todo_write → read_file → edit_file → todo_write → grep → grep → todo_write | PASS |
| traj_07_edit_then_count | read_file → edit_file → grep | list_dir → read_file → edit_file → read_file | PASS |
| traj_08_do_the_todo | grep → read_file → edit_file | read_file → edit_file | PASS |
| traj_09_turn_off_debug | grep → edit_file | grep → read_file → read_file → edit_file | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | list_dir → list_dir → read_file → grep → read_file → edit_file → read_file | PASS |
| traj_11_rewrite_readme_after_reading | read_file → read_file → write_file | list_dir → read_file → read_file → edit_file | PASS |
| traj_12_change_rate_then_answer | read_file → edit_file | list_dir → read_file → edit_file → run_shell | PASS |
| traj_13_look_up_in_big_file | grep → grep | read_file → grep → read_file → grep → grep → grep | **FAIL** |
| traj_14_two_bugs_two_files | read_file → edit_file → read_file → edit_file | grep → read_file → grep → read_file → edit_file → edit_file → run_shell | PASS |
| traj_15_search_with_no_results | grep → read_file | list_dir → read_file → grep → grep → grep → grep → read_file | PASS |
## Run 120b_listdir_desc_1

**4/4 passed** (4 passed, 0 failed, 0 aborted) · 32,431 tokens · 62s (46s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_04_who_imports | PASS | 7 | 9,721 | 1,638 | 5.6s | 0× (0s) | 0 |  |
| traj_05_fix_near_end_of_big_file | PASS | 5 | 11,277 | 2,684 | 50.0s | 3× (46s) | 0 |  |
| traj_09_turn_off_debug | PASS | 3 | 3,727 | 1,277 | 2.3s | 0× (0s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 5 | 7,706 | 1,716 | 3.7s | 0× (0s) | 0 |  |
| **total** | **4/4** | 20 | 32,431 | 2,684 | 61.7s | 3× (46s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_04_who_imports | grep → read_file → read_file | list_dir → list_dir → read_file → grep → read_file → read_file | PASS |
| traj_05_fix_near_end_of_big_file | grep → read_file → edit_file | read_file → grep → read_file → edit_file | PASS |
| traj_09_turn_off_debug | grep → edit_file | grep → edit_file | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | read_file → grep → edit_file → read_file | PASS |
## Run 120b_listdir_desc_2

**4/4 passed** (4 passed, 0 failed, 0 aborted) · 22,339 tokens · 14s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_04_who_imports | PASS | 4 | 5,363 | 1,428 | 4.0s | 0× (0s) | 0 |  |
| traj_05_fix_near_end_of_big_file | PASS | 4 | 5,345 | 1,447 | 3.9s | 0× (0s) | 0 |  |
| traj_09_turn_off_debug | PASS | 3 | 3,688 | 1,269 | 2.6s | 0× (0s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 5 | 7,943 | 1,722 | 3.7s | 0× (0s) | 0 |  |
| **total** | **4/4** | 16 | 22,339 | 1,722 | 14.1s | 0× (0s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_04_who_imports | grep → read_file → read_file | grep → read_file → read_file | PASS |
| traj_05_fix_near_end_of_big_file | grep → read_file → edit_file | grep → read_file → edit_file | PASS |
| traj_09_turn_off_debug | grep → edit_file | grep → edit_file | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | read_file → grep → edit_file → read_file | PASS |
## Run 120b_traj16_1

**1/1 passed** (1 passed, 0 failed, 0 aborted) · 2,497 tokens · 1s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_16_what_is_in_docs | PASS | 2 | 2,497 | 1,318 | 1.3s | 0× (0s) | 0 |  |
| **total** | **1/1** | 2 | 2,497 | 1,318 | 1.3s | 0× (0s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_16_what_is_in_docs | list_dir | list_dir | PASS |
## Run 120b_traj16_3

**3/3 passed** (3 passed, 0 failed, 0 aborted) · 17,310 tokens · 17s (6s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_04_who_imports | PASS | 4 | 5,595 | 1,499 | 3.5s | 0× (0s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 6 | 9,419 | 1,901 | 11.4s | 2× (6s) | 0 |  |
| traj_16_what_is_in_docs | PASS | 2 | 2,296 | 1,148 | 1.9s | 0× (0s) | 0 |  |
| **total** | **3/3** | 12 | 17,310 | 1,901 | 16.8s | 2× (6s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_04_who_imports | grep → read_file → read_file | grep → read_file → read_file | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | read_file → grep → read_file → edit_file → read_file | PASS |
| traj_16_what_is_in_docs | list_dir | list_dir | PASS |
## Run 120b_edit_snippet_1

**4/4 passed** (4 passed, 0 failed, 0 aborted) · 42,405 tokens · 115s (94s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_06_todo_add_two_functions | PASS | 10 | 16,421 | 2,211 | 26.3s | 4× (19s) | 2 |  |
| traj_07_edit_then_count | PASS | 4 | 6,581 | 1,942 | 18.2s | 3× (14s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 8 | 14,174 | 2,308 | 68.0s | 6× (61s) | 1 |  |
| traj_12_change_rate_then_answer | PASS | 4 | 5,229 | 1,414 | 2.5s | 0× (0s) | 0 |  |
| **total** | **4/4** | 26 | 42,405 | 2,308 | 115.0s | 13× (94s) | 3 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | grep → repo_browser.list_dir → list_dir → repo_browser.read_file → read_file → edit_file → grep → grep → todo_write | PASS |
| traj_07_edit_then_count | read_file → edit_file → grep | read_file → read_file → edit_file | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | grep → read_file → grep → read_file → run_shell → edit_file → read_file | PASS |
| traj_12_change_rate_then_answer | read_file → edit_file | grep → read_file → edit_file | PASS |
## Run 120b_list_read

**1/1 passed** (1 passed, 0 failed, 0 aborted) · 8,088 tokens · 5s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_07_edit_then_count | PASS | 5 | 8,088 | 1,830 | 4.8s | 0× (0s) | 0 |  |
| **total** | **1/1** | 5 | 8,088 | 1,830 | 4.8s | 0× (0s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_07_edit_then_count | read_file → edit_file → grep | grep → read_file → edit_file → grep | PASS |
## Run 120b_read_dedupe_1

**2/2 passed** (2 passed, 0 failed, 0 aborted) · 22,468 tokens · 66s (49s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_07_edit_then_count | PASS | 6 | 9,465 | 1,847 | 16.9s | 1× (11s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 7 | 13,003 | 2,346 | 49.0s | 3× (38s) | 0 |  |
| **total** | **2/2** | 13 | 22,468 | 2,346 | 65.9s | 4× (49s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_07_edit_then_count | read_file → edit_file → grep | grep → list_dir → read_file → edit_file → grep | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | grep → read_file → grep → read_file → edit_file → read_file | PASS |
## Run 120b_grep_result_1

**4/4 passed** (4 passed, 0 failed, 0 aborted) · 66,310 tokens · 219s (195s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_06_todo_add_two_functions | PASS | 13 | 29,401 | 2,963 | 122.9s | 9× (113s) | 0 |  |
| traj_07_edit_then_count | PASS | 4 | 6,654 | 1,830 | 18.5s | 2× (16s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 6 | 10,636 | 2,066 | 30.4s | 4× (26s) | 0 |  |
| traj_15_search_with_no_results | PASS | 10 | 19,619 | 2,283 | 47.7s | 6× (40s) | 0 |  |
| **total** | **4/4** | 33 | 66,310 | 2,963 | 219.4s | 21× (195s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | grep → list_dir → read_file → todo_write → edit_file → todo_write → read_file → edit_file → todo_write → grep → grep → todo_write | PASS |
| traj_07_edit_then_count | read_file → edit_file → grep | grep → read_file → edit_file | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | list_dir → read_file → read_file → edit_file → read_file | PASS |
| traj_15_search_with_no_results | grep → read_file | grep → grep → grep → grep → grep → grep → list_dir → read_file → read_file | PASS |
## Run 120b_range_todo_1

**4/4 passed** (4 passed, 0 failed, 0 aborted) · 46,676 tokens · 105s (90s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_06_todo_add_two_functions | PASS | 7 | 15,083 | 2,560 | 40.2s | 2× (35s) | 0 |  |
| traj_07_edit_then_count | PASS | 5 | 9,691 | 2,144 | 13.2s | 3× (10s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 4 | 7,852 | 2,105 | 26.0s | 2× (23s) | 0 |  |
| traj_13_look_up_in_big_file | PASS | 5 | 14,050 | 3,142 | 25.8s | 3× (22s) | 0 |  |
| **total** | **4/4** | 21 | 46,676 | 3,142 | 105.2s | 10× (90s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | list_dir → read_file → edit_file → grep → grep → todo_write | PASS |
| traj_07_edit_then_count | read_file → edit_file → grep | list_dir → read_file → edit_file → grep | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | read_file → edit_file → read_file | PASS |
| traj_13_look_up_in_big_file | grep → grep | read_file → read_file → grep → grep | PASS |
## Run qwen_todo_check

**1/1 passed** (1 passed, 0 failed, 0 aborted) · 30,338 tokens · 117s (108s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_06_todo_add_two_functions | PASS | 12 | 30,338 | 3,167 | 117.4s | 9× (108s) | 0 |  |
| **total** | **1/1** | 12 | 30,338 | 3,167 | 117.4s | 9× (108s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | todo_write → list_dir → read_file → edit_file → todo_write → read_file → edit_file → todo_write → grep → grep → todo_write | PASS |
## Run nemotron_eval_2

**1/1 passed** (1 passed, 0 failed, 0 aborted) · 32,543 tokens · 31s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_06_todo_add_two_functions | PASS | 10 | 32,543 | 3,932 | 30.8s | 0× (0s) | 0 |  |
| **total** | **1/1** | 10 | 32,543 | 3,932 | 30.8s | 0× (0s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | todo_write → read_file → todo_write → edit_file → todo_write → edit_file → todo_write → read_file → todo_write | PASS |
## Run nemotron_eval_3

**1/1 passed** (1 passed, 0 failed, 0 aborted) · 24,789 tokens · 29s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_06_todo_add_two_functions | PASS | 8 | 24,789 | 3,626 | 29.4s | 0× (0s) | 0 |  |
| **total** | **1/1** | 8 | 24,789 | 3,626 | 29.4s | 0× (0s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | todo_write → read_file → todo_write → edit_file → todo_write → read_file → todo_write | PASS |
## Run gemini_traj06_1

**1/1 passed** (1 passed, 0 failed, 0 aborted) · 22,651 tokens · 15s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_06_todo_add_two_functions | PASS | 9 | 22,651 | 3,050 | 14.7s | 0× (0s) | 0 |  |
| **total** | **1/1** | 9 | 22,651 | 3,050 | 14.7s | 0× (0s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → read_file → todo_write | PASS |
## Run gemini_check_3

**3/3 passed** (3 passed, 0 failed, 0 aborted) · 24,447 tokens · 22s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_07_edit_then_count | PASS | 5 | 10,145 | 2,228 | 9.4s | 0× (0s) | 0 |  |
| traj_10_delete_function_without_shell | PASS | 3 | 5,869 | 2,042 | 4.9s | 0× (0s) | 0 |  |
| traj_13_look_up_in_big_file | PASS | 4 | 8,433 | 2,289 | 7.3s | 0× (0s) | 0 |  |
| **total** | **3/3** | 12 | 24,447 | 2,289 | 21.6s | 0× (0s) | 0 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_07_edit_then_count | read_file → edit_file → grep | list_dir → read_file → edit_file → read_file | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | read_file → edit_file | PASS |
| traj_13_look_up_in_big_file | grep → grep | grep → read_file → grep | PASS |
## Run gemini_flash_lite_all_1

**12/16 passed** (12 passed, 2 failed, 2 aborted) · 190,292 tokens · 194s (18s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_01_find_then_fix | PASS | 9 | 20,330 | 2,622 | 14.2s | 0× (0s) | 1 |  |
| traj_02_explain_call_chain | **FAIL** | 3 | 5,777 | 1,951 | 8.7s | 0× (0s) | 0 | answer: tea: $2.5 |
| traj_03_rename_across_three_files | *ABORTED* | 14 | 38,533 | 3,380 | 29.2s | 5× (7s) | 1 | aborted: RequestTooLarge: context_length : about 6063 tokens after trimming; budget is 6000 |
| traj_04_who_imports | PASS | 2 | 3,778 | 1,884 | 6.2s | 0× (0s) | 0 |  |
| traj_05_fix_near_end_of_big_file | PASS | 6 | 16,533 | 3,179 | 10.5s | 0× (0s) | 1 |  |
| traj_06_todo_add_two_functions | *ABORTED* | 2 | 3,957 | 1,999 | 13.1s | 6× (7s) | 0 | aborted: RateLimitError: Error code: 429 - [{'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billi |
| traj_07_edit_then_count | PASS | 6 | 12,687 | 2,366 | 14.2s | 0× (0s) | 1 |  |
| traj_08_do_the_todo | PASS | 3 | 5,921 | 2,040 | 8.2s | 0× (0s) | 0 |  |
| traj_09_turn_off_debug | PASS | 5 | 9,842 | 2,090 | 10.3s | 0× (0s) | 1 |  |
| traj_10_delete_function_without_shell | PASS | 3 | 6,028 | 2,138 | 4.0s | 0× (0s) | 0 |  |
| traj_11_rewrite_readme_after_reading | **FAIL** | 6 | 11,905 | 2,113 | 12.5s | 0× (0s) | 1 | test: AssertionError |
| traj_12_change_rate_then_answer | PASS | 4 | 8,063 | 2,124 | 5.5s | 0× (0s) | 1 |  |
| traj_13_look_up_in_big_file | PASS | 4 | 8,525 | 2,359 | 7.5s | 0× (0s) | 0 |  |
| traj_14_two_bugs_two_files | PASS | 10 | 24,638 | 3,039 | 30.2s | 6× (4s) | 1 |  |
| traj_15_search_with_no_results | PASS | 5 | 10,064 | 2,103 | 14.1s | 0× (0s) | 0 |  |
| traj_16_what_is_in_docs | PASS | 2 | 3,711 | 1,862 | 5.6s | 1× (0s) | 0 |  |
| **total** | **12/16** | 84 | 190,292 | 3,380 | 193.9s | 18× (18s) | 8 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_01_find_then_fix | todo_write → grep → read_file → edit_file → todo_write | todo_write → grep → read_file → todo_write → edit_file → todo_write → run_shell → todo_write | PASS |
| traj_02_explain_call_chain | read_file → grep → read_file | grep → read_file | **FAIL** |
| traj_03_rename_across_three_files | grep → edit_file → edit_file → edit_file | todo_write → grep → todo_write → read_file → edit_file → read_file → edit_file → edit_file → read_file → edit_file → edit_file → todo_write → run_shell → grep | *ABORTED* |
| traj_04_who_imports | grep → read_file → read_file | grep | PASS |
| traj_05_fix_near_end_of_big_file | grep → read_file → edit_file | read_file → grep → read_file → edit_file → run_shell | PASS |
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | todo_write → read_file | *ABORTED* |
| traj_07_edit_then_count | read_file → edit_file → grep | list_dir → read_file → edit_file → run_shell → read_file | PASS |
| traj_08_do_the_todo | grep → read_file → edit_file | read_file → edit_file | PASS |
| traj_09_turn_off_debug | grep → edit_file | grep → read_file → edit_file → run_shell | PASS |
| traj_10_delete_function_without_shell | grep → read_file → edit_file | read_file → edit_file | PASS |
| traj_11_rewrite_readme_after_reading | read_file → read_file → write_file | list_dir → read_file → write_file → read_file → write_file | **FAIL** |
| traj_12_change_rate_then_answer | read_file → edit_file | read_file → edit_file → run_shell | PASS |
| traj_13_look_up_in_big_file | grep → grep | grep → read_file → grep | PASS |
| traj_14_two_bugs_two_files | read_file → edit_file → read_file → edit_file | todo_write → read_file → read_file → run_shell → todo_write → edit_file → todo_write → edit_file → todo_write | PASS |
| traj_15_search_with_no_results | grep → read_file | grep → grep → list_dir → read_file | PASS |
| traj_16_what_is_in_docs | list_dir | list_dir | PASS |
## Run gemini_flash_lite_rerun_1

**2/2 passed** (2 passed, 0 failed, 0 aborted) · 78,095 tokens · 46s (0s waiting on rate limits)

Note: 

| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |
|---|---|---|---|---|---|---|---|---|
| traj_03_rename_across_three_files | PASS | 18 | 52,294 | 3,854 | 30.2s | 1× (0s) | 1 |  |
| traj_06_todo_add_two_functions | PASS | 10 | 25,801 | 3,148 | 15.4s | 0× (0s) | 1 |  |
| **total** | **2/2** | 28 | 78,095 | 3,854 | 45.6s | 1× (0s) | 2 | |

**Flows**

| item | designed | actual | result |
|---|---|---|---|
| traj_03_rename_across_three_files | grep → edit_file → edit_file → edit_file | todo_write → grep → read_file → read_file → read_file → grep → todo_write → edit_file → edit_file → edit_file → edit_file → edit_file → todo_write → grep → run_shell → list_dir → todo_write | PASS |
| traj_06_todo_add_two_functions | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → grep → todo_write | todo_write → read_file → edit_file → todo_write → edit_file → todo_write → read_file → run_shell → todo_write | PASS |