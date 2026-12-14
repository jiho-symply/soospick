# INRC-II 2-Stage Benchmark Summary

## Aggregate by Runner

| Runner         | S1 Valid   | S1 Avg Soft   | S1 Gap %   | S2 Normal Valid   | S2 Avg Gold Obj   | S2 Gap % (Same Base)   | S2 Avg Changes   | S2 Infeasible   | Parse Exact   |   Avg Time (s) |   Avg Tokens |
|:---------------|:-----------|:--------------|:-----------|:------------------|:------------------|:-----------------------|:-----------------|:----------------|:--------------|---------------:|-------------:|
| oracle         | 4/4        | 2655.0        | 0.00%      | 3/3               | 2766.7            | 0.00%                  | 18.0             | 1/1             | -             |         53.147 |            0 |
| agent          | 4/4        | 3695.0        | 34.61%     | 3/3               | 4051.7            | 15.13%                 | 115.7            | 1/1             | 0.984         |         63.439 |        10794 |
| agent_no_rag   | 4/4        | 3663.8        | 38.00%     | 3/3               | 4126.7            | 18.22%                 | 92.3             | 1/1             | 1.000         |         63.008 |         5993 |
| agent_no_retry | 4/4        | 3731.2        | 40.54%     | 1/3               | 4115.0            | 14.46%                 | 141.0            | 1/1             | 0.992         |         46.65  |         8739 |
| llm_only       | 0/4        | -             | -          | 0/0               | -                 | -                      | -                | 0/0             | 0.000         |          8.059 |         5274 |
| greedy         | 0/4        | 28005.0       | -          | 0/0               | -                 | -                      | -                | 0/0             | 0.000         |          0.005 |            0 |


## Aggregate by Runner & Instance

| Runner         | Instance      | S1 Valid   | S1 Avg Soft   | S2 Normal Valid   | S2 Avg Changes   | S2 Infeasible   |   Avg Time (s) |
|:---------------|:--------------|:-----------|:--------------|:------------------|:-----------------|:----------------|---------------:|
| oracle         | inrc2_30n_28d | 4/4        | 2655.0        | 3/3               | 18.0             | 1/1             |         53.147 |
| agent          | inrc2_30n_28d | 4/4        | 3695.0        | 3/3               | 115.7            | 1/1             |         63.439 |
| agent_no_rag   | inrc2_30n_28d | 4/4        | 3663.8        | 3/3               | 92.3             | 1/1             |         63.008 |
| agent_no_retry | inrc2_30n_28d | 4/4        | 3731.2        | 1/3               | 141.0            | 1/1             |         46.65  |
| llm_only       | inrc2_30n_28d | 0/4        | -             | 0/0               | -                | 0/0             |          8.059 |
| greedy         | inrc2_30n_28d | 0/4        | 28005.0       | 0/0               | -                | 0/0             |          0.005 |


## Realistic Schedule Quality (Stage 1 Avg)

| Runner         | Valid S1   | Night Std   | Night Spread (Max-Min)   | Max Consec Night   | N->1OFF->E/D   | 1-Day OFF   |
|:---------------|:-----------|:------------|:-------------------------|:-------------------|:---------------|:------------|
| oracle         | 4/4        | 3.22        | 8.0                      | 5.0                | 0.0            | 7.0         |
| agent          | 4/4        | 1.85        | 4.0                      | 3.0                | 0.0            | 1.0         |
| agent_no_rag   | 4/4        | 1.92        | 3.5                      | 3.0                | 0.0            | 1.5         |
| agent_no_retry | 4/4        | 2.02        | 2.8                      | 3.0                | 0.0            | 1.5         |
| llm_only       | 0/4        | -           | -                        | -                  | -              | -           |
| greedy         | 0/4        | -           | -                        | -                  | -              | -           |


## Per-Case Results

| runner         | instance      | scenario            |   seed | stage      | as_of      | status     | valid   |   eval_matches_gold |   hard_errors |   soft_total |   gold_objective |   gap_pct |   changes |   parse_exact_rate |   elapsed_sec |
|:---------------|:--------------|:--------------------|-------:|:-----------|:-----------|:-----------|:--------|--------------------:|--------------:|-------------:|-----------------:|----------:|----------:|-------------------:|--------------:|
| oracle         | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         2565 |             2685 |      0    |        24 |           nan      |       60.7931 |
| agent          | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3765 |             3765 |     37.16 |       nan |             0.9677 |       78.49   |
| agent          | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         3555 |             4035 |      9.35 |        96 |             0.9688 |       66.67   |
| agent_no_rag   | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3585 |             3585 |     35.03 |       nan |             1      |       71.32   |
| agent_no_rag   | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         3440 |             4020 |     21.45 |       116 |             1      |       67.47   |
| agent_no_retry | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3850 |             3850 |     45.01 |       nan |             1      |       73.62   |
| agent_no_retry | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | error      | False   |                 nan |           nan |          nan |              nan |    nan    |       nan |             0.9688 |        2.4    |
| llm_only       | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                 nan |             1 |          nan |              nan |    nan    |       nan |             0      |        7.5479 |
| greedy         | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | False   |                   1 |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |
| oracle         | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         2800 |             2895 |      0    |        19 |           nan      |       60.6008 |
| agent          | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3500 |             3500 |     27.5  |       nan |             0.9677 |       79.88   |
| agent          | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         3465 |             4245 |     24.85 |       156 |             0.9688 |       66.94   |
| agent_no_rag   | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3680 |             3680 |     38.61 |       nan |             1      |       76.07   |
| agent_no_rag   | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         3575 |             3940 |     11.77 |        73 |             1      |       65.4    |
| agent_no_retry | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3845 |             3845 |     44.82 |       nan |             1      |       75.13   |
| agent_no_retry | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         3410 |             4115 |     14.46 |       141 |             1      |       65.36   |
| llm_only       | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                 nan |             1 |          nan |              nan |    nan    |       nan |             0      |        9.4648 |
| greedy         | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | False   |                   1 |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |
| oracle         | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         2665 |             2720 |      0    |        11 |           nan      |       60.6032 |
| agent          | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3590 |             3590 |     30.78 |       nan |             1      |       70.69   |
| agent          | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         3400 |             3875 |     11.19 |        95 |             1      |       67.88   |
| agent_no_rag   | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3770 |             3770 |     42    |       nan |             1      |       73.71   |
| agent_no_rag   | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    |                   1 |             0 |         3980 |             4420 |     21.43 |        88 |             1      |       68.1    |
| agent_no_retry | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3610 |             3610 |     35.97 |       nan |             1      |       71.96   |
| agent_no_retry | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | error      | False   |                 nan |           nan |          nan |              nan |    nan    |       nan |             0.9697 |        6.76   |
| llm_only       | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                 nan |             1 |          nan |              nan |    nan    |       nan |             0      |        7.4028 |
| greedy         | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | False   |                   1 |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |
| oracle         | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                 nan |           nan |          nan |              nan |    nan    |       nan |           nan      |        0.5706 |
| agent          | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3925 |             3925 |     42.99 |       nan |             1      |       72.24   |
| agent          | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                     |           nan |          nan |              nan |    nan    |       nan |             1      |        4.72   |
| agent_no_rag   | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3620 |             3620 |     36.35 |       nan |             1      |       76.43   |
| agent_no_rag   | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                 nan |           nan |          nan |              nan |    nan    |       nan |             1      |        5.56   |
| agent_no_retry | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |                   1 |             0 |         3620 |             3620 |     36.35 |       nan |             1      |       73.27   |
| agent_no_retry | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                 nan |           nan |          nan |              nan |    nan    |       nan |             1      |        4.7    |
| llm_only       | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                 nan |             1 |          nan |              nan |    nan    |       nan |             0      |        7.8188 |
| greedy         | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | False   |                   1 |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |
