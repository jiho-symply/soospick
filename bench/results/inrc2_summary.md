# INRC-II 2-Stage Benchmark Summary

## Aggregate by Runner

| Runner        | S1 Valid   |   S1 Avg Soft | S1 Gap %   | S2 Normal Valid   |   S2 Avg Soft |   S2 Avg Changes | S2 Infeasible   | Parse Exact   |   Avg Time (s) |   Avg Tokens |
|:--------------|:-----------|--------------:|:-----------|:------------------|--------------:|-----------------:|:----------------|:--------------|---------------:|-------------:|
| oracle        | 4/4        |          2560 | 0.00%      | 3/3               |        2571.7 |             24.3 | 1/1             | -             |         13.622 |            0 |
| agent_offline | 4/4        |          2550 | -0.39%     | 3/3               |        2505   |             15   | 1/1             | 1.000         |         13.626 |         5942 |
| greedy        | 0/4        |         28005 | -          | 0/3               |       28015   |              0   | 0/1             | 0.000         |          0.003 |            0 |


## Aggregate by Runner & Instance

| Runner        | Instance      | S1 Valid   |   S1 Avg Soft | S2 Normal Valid   |   S2 Avg Changes | S2 Infeasible   |   Avg Time (s) |
|:--------------|:--------------|:-----------|--------------:|:------------------|-----------------:|:----------------|---------------:|
| oracle        | inrc2_30n_28d | 4/4        |          2560 | 3/3               |             24.3 | 1/1             |         13.622 |
| agent_offline | inrc2_30n_28d | 4/4        |          2550 | 3/3               |             15   | 1/1             |         13.626 |
| greedy        | inrc2_30n_28d | 0/4        |         28005 | 0/3               |              0   | 0/1             |          0.003 |


## Per-Case Results

| runner        | instance      | scenario            |   seed | stage      | as_of      | status     | valid   |   hard_errors |   soft_total |   gap_pct |   changes |   parse_exact_rate |   elapsed_sec |
|:--------------|:--------------|:--------------------|-------:|:-----------|:-----------|:-----------|:--------|--------------:|-------------:|----------:|----------:|-------------------:|--------------:|
| oracle        | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2560 |      0    |       nan |                nan |       15.5119 |
| oracle        | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    |             0 |         2575 |      0    |        27 |                nan |       15.4484 |
| agent_offline | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2510 |     -1.95 |       nan |                  1 |       15.55   |
| agent_offline | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    |             0 |         2440 |     -5.24 |         6 |                  1 |       15.59   |
| greedy        | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             1 |        28005 |    nan    |         0 |                  0 |        0.0022 |
| oracle        | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2560 |      0    |       nan |                nan |       15.5119 |
| oracle        | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    |             0 |         2560 |      0    |        18 |                nan |       15.4596 |
| agent_offline | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2570 |      0.39 |       nan |                  1 |       15.55   |
| agent_offline | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    |             0 |         2570 |      0.39 |        16 |                  1 |       15.51   |
| greedy        | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        28005 |    nan    |         0 |                  0 |        0.0021 |
| oracle        | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2560 |      0    |       nan |                nan |       15.5119 |
| oracle        | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    |             0 |         2580 |      0    |        28 |                nan |       15.5718 |
| agent_offline | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2540 |     -0.78 |       nan |                  1 |       15.55   |
| agent_offline | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    |             0 |         2505 |     -2.91 |        23 |                  1 |       15.61   |
| greedy        | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        28035 |    nan    |         0 |                  0 |        0.0021 |
| oracle        | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2560 |      0    |       nan |                nan |       15.5119 |
| oracle        | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |           nan |          nan |    nan    |       nan |                nan |        0.4502 |
| agent_offline | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |         2580 |      0.78 |       nan |                  1 |       15.63   |
| agent_offline | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |           nan |          nan |    nan    |       nan |                  1 |        0.02   |
| greedy        | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | feasible   | False   |             4 |        28005 |    nan    |         0 |                  0 |        0.0026 |
