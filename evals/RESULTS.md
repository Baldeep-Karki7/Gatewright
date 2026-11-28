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