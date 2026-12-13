# INRC-II 2-Stage Benchmark Summary

## Aggregate by Runner

| Runner        | S1 Valid   |   S1 Avg Soft | S1 Gap %   | S2 Normal Valid   |   S2 Avg Gold Obj | S2 Gap % (Same Base)   |   S2 Avg Changes | S2 Infeasible   | Parse Exact   |   Avg Time (s) |   Avg Tokens |
|:--------------|:-----------|--------------:|:-----------|:------------------|------------------:|:-----------------------|-----------------:|:----------------|:--------------|---------------:|-------------:|
| oracle        | 4/4        |        2615   | 0.00%      | 3/3               |            2711.7 | 0.00%                  |             15.3 | 1/1             | -             |         53.085 |            0 |
| agent_offline | 4/4        |        2287.5 | -12.52%    | 3/3               |            2348.3 | -0.47%                 |              6   | 1/1             | 1.000         |         43.864 |         6451 |
| greedy        | 0/4        |       28005   | -          | 0/3               |           28015   | -                      |              0   | 0/1             | 0.000         |          0.003 |            0 |


## Aggregate by Runner & Instance

| Runner        | Instance      | S1 Valid   |   S1 Avg Soft | S2 Normal Valid   |   S2 Avg Changes | S2 Infeasible   |   Avg Time (s) |
|:--------------|:--------------|:-----------|--------------:|:------------------|-----------------:|:----------------|---------------:|
| oracle        | inrc2_30n_28d | 4/4        |        2615   | 3/3               |             15.3 | 1/1             |         53.085 |
| agent_offline | inrc2_30n_28d | 4/4        |        2287.5 | 3/3               |              6   | 1/1             |         43.864 |
| greedy        | inrc2_30n_28d | 0/4        |       28005   | 0/3               |              0   | 0/1             |          0.003 |


## Per-Case Results

| runner        | instance      | scenario            |   seed | stage      | as_of      | status     | valid   | eval_matches_gold   |   hard_errors |   soft_total |   gold_objective |   gap_pct |   changes |   parse_exact_rate |   elapsed_sec |
|:--------------|:--------------|:--------------------|-------:|:-----------|:-----------|:-----------|:--------|:--------------------|--------------:|-------------:|-----------------:|----------:|----------:|-------------------:|--------------:|
| oracle        | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2615 |             2615 |      0    |       nan |                nan |       60.5958 |
| oracle        | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         2590 |             2605 |      0    |         3 |                nan |       60.5849 |
| agent_offline | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2270 |             2270 |    -13.19 |       nan |                  1 |       60.62   |
| agent_offline | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | optimal    | True    | True                |             0 |         2245 |             2265 |      0    |         4 |                  1 |       24.82   |
| greedy        | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |         0 |                  0 |        0.0022 |
| oracle        | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2615 |             2615 |      0    |       nan |                nan |       60.5958 |
| oracle        | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         2635 |             2750 |      0    |        23 |                nan |       60.581  |
| agent_offline | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2395 |             2395 |     -8.41 |       nan |                  1 |       60.55   |
| agent_offline | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         2455 |             2485 |     -1.19 |         6 |                  1 |       60.55   |
| greedy        | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | False   | True                |             2 |        28005 |            28005 |    nan    |         0 |                  0 |        0.0022 |
| oracle        | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2615 |             2615 |      0    |       nan |                nan |       60.5958 |
| oracle        | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         2680 |             2780 |      0    |        20 |                nan |       60.6053 |
| agent_offline | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2170 |             2170 |    -17.02 |       nan |                  1 |       60.56   |
| agent_offline | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | optimal    | True    | True                |             0 |         2255 |             2295 |     -0.22 |         8 |                  1 |       23.2    |
| greedy        | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | False   | True                |             2 |        28035 |            28035 |    nan    |         0 |                  0 |        0.0023 |
| oracle        | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2615 |             2615 |      0    |       nan |                nan |       60.5958 |
| oracle        | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                     |           nan |          nan |              nan |    nan    |       nan |                nan |        0.5294 |
| agent_offline | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2315 |             2315 |    -11.47 |       nan |                  1 |       60.59   |
| agent_offline | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                     |           nan |          nan |              nan |    nan    |       nan |                  1 |        0.02   |
| greedy        | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |                  0 |        0.0035 |
| greedy        | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | feasible   | False   | True                |             4 |        28005 |            28005 |    nan    |         0 |                  0 |        0.0035 |
