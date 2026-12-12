# INRC-II 2-Stage Benchmark Summary

## Aggregate by Runner

| Runner   | S1 Valid   |   S1 Avg Hard Err |   S1 Avg Soft | S2 Normal Valid   |   S2 Avg Hard Err |   S2 Avg Soft |   S2 Avg Changes | S2 Infeasible Detected   |   Avg Time (s) |
|:---------|:-----------|------------------:|--------------:|:------------------|------------------:|--------------:|-----------------:|:-------------------------|---------------:|
| oracle   | 36/36      |                 0 |       18600   | 27/27             |               0   |       18632.4 |              3.1 | 9/9                      |          5.575 |
| greedy   | 0/36       |                 1 |       46248.3 | 0/27              |               1.7 |       46258.3 |              0   | 0/9                      |          0.004 |


## Aggregate by Runner & Instance

| Runner   | Instance      | S1 Valid   |   S1 Avg Hard Err |   S1 Avg Soft | S2 Normal Valid   |   S2 Avg Changes | S2 Infeasible Detected   |   Avg Time (s) |
|:---------|:--------------|:-----------|------------------:|--------------:|:------------------|-----------------:|:-------------------------|---------------:|
| oracle   | inrc2_30n_28d | 12/12      |                 0 |         10180 | 9/9               |              4.1 | 3/3                      |          1.032 |
| greedy   | inrc2_30n_28d | 0/12       |                 1 |         28005 | 0/9               |              0   | 0/3                      |          0.003 |
| oracle   | inrc2_40n_28d | 12/12      |                 0 |         24045 | 9/9               |              2.1 | 3/3                      |          7.765 |
| greedy   | inrc2_40n_28d | 0/12       |                 1 |         52700 | 0/9               |              0   | 0/3                      |          0.004 |
| oracle   | inrc2_50n_28d | 12/12      |                 0 |         21575 | 9/9               |              3.2 | 3/3                      |          7.927 |
| greedy   | inrc2_50n_28d | 0/12       |                 1 |         58040 | 0/9               |              0   | 0/3                      |          0.005 |


## Per-Case Results

| runner   | instance      | scenario            |   seed | stage      | as_of      | status     | valid   |   hard_errors |   soft_total |   changes |   elapsed_sec |
|:---------|:--------------|:--------------------|-------:|:-----------|:-----------|:-----------|:--------|--------------:|-------------:|----------:|--------------:|
| oracle   | inrc2_30n_28d | single_sick         |      0 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | single_sick         |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        10295 |         1 |        0.1958 |
| greedy   | inrc2_30n_28d | single_sick         |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | single_sick         |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             1 |        28005 |         0 |        0.002  |
| oracle   | inrc2_30n_28d | single_sick         |      1 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | single_sick         |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        10180 |         0 |        0.2613 |
| greedy   | inrc2_30n_28d | single_sick         |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | single_sick         |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             1 |        28005 |         0 |        0.0026 |
| oracle   | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        10160 |         2 |        0.2497 |
| greedy   | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             1 |        28005 |         0 |        0.0022 |
| oracle   | inrc2_30n_28d | advance_notice      |      0 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | advance_notice      |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        10235 |        10 |        0.2009 |
| greedy   | inrc2_30n_28d | advance_notice      |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | advance_notice      |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             3 |        28005 |         0 |        0.0022 |
| oracle   | inrc2_30n_28d | advance_notice      |      1 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | advance_notice      |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        10090 |         2 |        0.2441 |
| greedy   | inrc2_30n_28d | advance_notice      |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | advance_notice      |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             2 |        28005 |         0 |        0.0024 |
| oracle   | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        10285 |         8 |        0.2223 |
| greedy   | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        28005 |         0 |        0.0022 |
| oracle   | inrc2_30n_28d | compound_disruption |      0 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | compound_disruption |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        10325 |         1 |        0.2065 |
| greedy   | inrc2_30n_28d | compound_disruption |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | compound_disruption |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             2 |        28035 |         0 |        0.0019 |
| oracle   | inrc2_30n_28d | compound_disruption |      1 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | compound_disruption |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        10050 |         1 |        0.2329 |
| greedy   | inrc2_30n_28d | compound_disruption |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | compound_disruption |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             2 |        28035 |         0 |        0.0024 |
| oracle   | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        10180 |        12 |        0.3167 |
| greedy   | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        28035 |         0 |        0.0021 |
| oracle   | inrc2_30n_28d | infeasible_shortage |      0 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | infeasible_shortage |      0 | 2_reroster | 2027-02-13 | infeasible | False   |           nan |          nan |       nan |        0.1228 |
| greedy   | inrc2_30n_28d | infeasible_shortage |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | infeasible_shortage |      0 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        28005 |         0 |        0.0021 |
| oracle   | inrc2_30n_28d | infeasible_shortage |      1 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | infeasible_shortage |      1 | 2_reroster | 2027-02-10 | infeasible | False   |           nan |          nan |       nan |        0.1249 |
| greedy   | inrc2_30n_28d | infeasible_shortage |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | infeasible_shortage |      1 | 2_reroster | 2027-02-10 | feasible   | False   |             4 |        28005 |         0 |        0.0024 |
| oracle   | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | optimal    | True    |             0 |        10180 |       nan |        1.8549 |
| oracle   | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |           nan |          nan |       nan |        0.1371 |
| greedy   | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        28005 |       nan |        0.0032 |
| greedy   | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | feasible   | False   |             4 |        28005 |         0 |        0.0024 |
| oracle   | inrc2_40n_28d | single_sick         |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | single_sick         |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        24045 |         0 |        0.2992 |
| greedy   | inrc2_40n_28d | single_sick         |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | single_sick         |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             1 |        52700 |         0 |        0.0025 |
| oracle   | inrc2_40n_28d | single_sick         |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | single_sick         |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        24015 |         3 |        0.3666 |
| greedy   | inrc2_40n_28d | single_sick         |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | single_sick         |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             1 |        52700 |         0 |        0.0034 |
| oracle   | inrc2_40n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        24045 |         0 |        0.3395 |
| greedy   | inrc2_40n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             1 |        52700 |         0 |        0.0029 |
| oracle   | inrc2_40n_28d | advance_notice      |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | advance_notice      |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        24330 |         7 |        0.314  |
| greedy   | inrc2_40n_28d | advance_notice      |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | advance_notice      |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             3 |        52700 |         0 |        0.0027 |
| oracle   | inrc2_40n_28d | advance_notice      |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | advance_notice      |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        24045 |         0 |        0.3476 |
| greedy   | inrc2_40n_28d | advance_notice      |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | advance_notice      |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             1 |        52700 |         0 |        0.0034 |
| oracle   | inrc2_40n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        24045 |         0 |        0.326  |
| greedy   | inrc2_40n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             3 |        52700 |         0 |        0.0029 |
| oracle   | inrc2_40n_28d | compound_disruption |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | compound_disruption |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        24120 |         2 |        0.3058 |
| greedy   | inrc2_40n_28d | compound_disruption |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | compound_disruption |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             2 |        52730 |         0 |        0.0027 |
| oracle   | inrc2_40n_28d | compound_disruption |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | compound_disruption |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        24020 |         4 |        0.3462 |
| greedy   | inrc2_40n_28d | compound_disruption |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | compound_disruption |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             2 |        52730 |         0 |        0.0034 |
| oracle   | inrc2_40n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        24010 |         3 |        0.3989 |
| greedy   | inrc2_40n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        52730 |         0 |        0.0029 |
| oracle   | inrc2_40n_28d | infeasible_shortage |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | infeasible_shortage |      0 | 2_reroster | 2027-02-14 | infeasible | False   |           nan |          nan |       nan |        0.1581 |
| greedy   | inrc2_40n_28d | infeasible_shortage |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | infeasible_shortage |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             2 |        52700 |         0 |        0.0029 |
| oracle   | inrc2_40n_28d | infeasible_shortage |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | infeasible_shortage |      1 | 2_reroster | 2027-02-10 | infeasible | False   |           nan |          nan |       nan |        0.1653 |
| greedy   | inrc2_40n_28d | infeasible_shortage |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | infeasible_shortage |      1 | 2_reroster | 2027-02-10 | feasible   | False   |             5 |        52700 |         0 |        0.0035 |
| oracle   | inrc2_40n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        24045 |       nan |       15.235  |
| oracle   | inrc2_40n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-09 | infeasible | False   |           nan |          nan |       nan |        0.1612 |
| greedy   | inrc2_40n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        52700 |       nan |        0.0044 |
| greedy   | inrc2_40n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-09 | feasible   | False   |             4 |        52700 |         0 |        0.0032 |
| oracle   | inrc2_50n_28d | single_sick         |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | single_sick         |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        21745 |         2 |        0.3786 |
| greedy   | inrc2_50n_28d | single_sick         |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | single_sick         |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             1 |        58040 |         0 |        0.0034 |
| oracle   | inrc2_50n_28d | single_sick         |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | single_sick         |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        21545 |         4 |        0.4825 |
| greedy   | inrc2_50n_28d | single_sick         |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | single_sick         |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             1 |        58040 |         0 |        0.0043 |
| oracle   | inrc2_50n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        21575 |         0 |        0.4185 |
| greedy   | inrc2_50n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             1 |        58040 |         0 |        0.0038 |
| oracle   | inrc2_50n_28d | advance_notice      |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | advance_notice      |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        21585 |         4 |        0.3844 |
| greedy   | inrc2_50n_28d | advance_notice      |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | advance_notice      |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             3 |        58040 |         0 |        0.0035 |
| oracle   | inrc2_50n_28d | advance_notice      |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | advance_notice      |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        21690 |         6 |        0.4501 |
| greedy   | inrc2_50n_28d | advance_notice      |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | advance_notice      |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             1 |        58040 |         0 |        0.0043 |
| oracle   | inrc2_50n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        21605 |         2 |        0.3787 |
| greedy   | inrc2_50n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        58040 |         0 |        0.0036 |
| oracle   | inrc2_50n_28d | compound_disruption |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | compound_disruption |      0 | 2_reroster | 2027-02-14 | optimal    | True    |             0 |        21780 |         3 |        0.3593 |
| greedy   | inrc2_50n_28d | compound_disruption |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | compound_disruption |      0 | 2_reroster | 2027-02-14 | feasible   | False   |             2 |        58070 |         0 |        0.0034 |
| oracle   | inrc2_50n_28d | compound_disruption |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | compound_disruption |      1 | 2_reroster | 2027-02-09 | optimal    | True    |             0 |        21700 |         5 |        0.4736 |
| greedy   | inrc2_50n_28d | compound_disruption |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | compound_disruption |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             2 |        58070 |         0 |        0.0046 |
| oracle   | inrc2_50n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | optimal    | True    |             0 |        21375 |         3 |        0.483  |
| greedy   | inrc2_50n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | False   |             2 |        58070 |         0 |        0.0038 |
| oracle   | inrc2_50n_28d | infeasible_shortage |      0 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | infeasible_shortage |      0 | 2_reroster | 2027-02-12 | infeasible | False   |           nan |          nan |       nan |        0.1962 |
| greedy   | inrc2_50n_28d | infeasible_shortage |      0 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | infeasible_shortage |      0 | 2_reroster | 2027-02-12 | feasible   | False   |             3 |        58040 |         0 |        0.0038 |
| oracle   | inrc2_50n_28d | infeasible_shortage |      1 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | infeasible_shortage |      1 | 2_reroster | 2027-02-09 | infeasible | False   |           nan |          nan |       nan |        0.2064 |
| greedy   | inrc2_50n_28d | infeasible_shortage |      1 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | infeasible_shortage |      1 | 2_reroster | 2027-02-09 | feasible   | False   |             2 |        58040 |         0 |        0.0043 |
| oracle   | inrc2_50n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    |             0 |        21575 |       nan |       15.4869 |
| oracle   | inrc2_50n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-14 | infeasible | False   |           nan |          nan |       nan |        0.1956 |
| greedy   | inrc2_50n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | False   |             1 |        58040 |       nan |        0.0056 |
| greedy   | inrc2_50n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-14 | feasible   | False   |             4 |        58040 |         0 |        0.0033 |
