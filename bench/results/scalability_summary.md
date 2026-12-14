# Axis 1 Extension: Ward-Size Scalability (30n vs 40n vs 50n)

## Scalability Summary by Instance & Runner

| Instance      | Runner       | S1 Valid   | S1 Avg Soft   | Night Spread   | Max Consec N   | 1-Day OFF   | S2 Single Sick Valid   | S2 Changes   | S2 Infeasible   |   Avg Time (s) |
|:--------------|:-------------|:-----------|:--------------|:---------------|:---------------|:------------|:-----------------------|:-------------|:----------------|---------------:|
| inrc2_30n_28d | oracle       | 2/2        | 2655.0        | 8.0            | 5.0            | 7.0         | 1/1                    | 24.0         | 1/1             |          45.67 |
| inrc2_30n_28d | agent        | 2/2        | 3845.0        | 3.0            | 3.0            | 1.0         | 1/1                    | 96.0         | 1/1             |          55.53 |
| inrc2_30n_28d | agent_no_rag | 2/2        | 3602.5        | 4.0            | 3.0            | 1.5         | 1/1                    | 116.0        | 1/1             |          55.2  |
| inrc2_30n_28d | greedy       | 0/2        | -             | -              | -              | -           | -                      | -            | -               |           0.01 |
| inrc2_40n_28d | oracle       | 2/2        | 3115.0        | 9.0            | 5.0            | 7.0         | 1/1                    | 45.0         | 1/1             |          45.77 |
| inrc2_40n_28d | agent        | 2/2        | 4887.5        | 2.5            | 3.0            | 2.5         | 1/1                    | 99.0         | 1/1             |          55.41 |
| inrc2_40n_28d | agent_no_rag | 2/2        | 4737.5        | 4.0            | 3.0            | 0.5         | 1/1                    | 144.0        | 1/1             |          54.81 |
| inrc2_40n_28d | greedy       | 0/2        | -             | -              | -              | -           | -                      | -            | -               |           0    |
| inrc2_50n_28d | oracle       | 2/2        | 4105.0        | 12.0           | 5.0            | 23.0        | 1/1                    | 73.0         | 1/1             |          46.16 |
| inrc2_50n_28d | agent        | 2/2        | 5372.5        | 5.5            | 3.0            | 1.0         | 1/1                    | 210.0        | 1/1             |          56.36 |
| inrc2_50n_28d | agent_no_rag | 2/2        | 5342.5        | 6.0            | 3.0            | 1.0         | 1/1                    | 136.0        | 1/1             |          56.3  |
| inrc2_50n_28d | greedy       | 0/2        | -             | -              | -              | -           | -                      | -            | -               |           0.01 |


## Per-Case Results

| instance      | runner       | scenario            |   seed | stage      | status     | valid   |   soft_total |   night_spread |   max_consec_night |   one_day_off_count |   changes |   parse_exact_rate |   elapsed_sec |
|:--------------|:-------------|:--------------------|-------:|:-----------|:-----------|:--------|-------------:|---------------:|-------------------:|--------------------:|----------:|-------------------:|--------------:|
| inrc2_30n_28d | oracle       | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         2655 |              8 |                  5 |                   7 |       nan |           nan      |       60.6525 |
| inrc2_30n_28d | oracle       | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |           nan      |        0.5706 |
| inrc2_30n_28d | agent        | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         3925 |              3 |                  3 |                   1 |       nan |             1      |       72.24   |
| inrc2_30n_28d | agent        | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |             1      |        4.72   |
| inrc2_30n_28d | agent_no_rag | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         3620 |              4 |                  3 |                   3 |       nan |             1      |       76.43   |
| inrc2_30n_28d | agent_no_rag | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |             1      |        5.56   |
| inrc2_30n_28d | greedy       | infeasible_shortage |     42 | 1_initial  | feasible   | False   |        28005 |             11 |                  6 |                 157 |       nan |             0      |        0.0052 |
| inrc2_30n_28d | oracle       | single_sick         |     42 | 1_initial  | feasible   | True    |         2655 |              8 |                  5 |                   7 |       nan |           nan      |       60.6525 |
| inrc2_30n_28d | oracle       | single_sick         |     42 | 2_reroster | feasible   | True    |         2565 |              8 |                  5 |                   7 |        24 |           nan      |       60.7931 |
| inrc2_30n_28d | agent        | single_sick         |     42 | 1_initial  | feasible   | True    |         3765 |              3 |                  3 |                   1 |       nan |             0.9677 |       78.49   |
| inrc2_30n_28d | agent        | single_sick         |     42 | 2_reroster | feasible   | True    |         3555 |              3 |                  3 |                   1 |        96 |             0.9688 |       66.67   |
| inrc2_30n_28d | agent_no_rag | single_sick         |     42 | 1_initial  | feasible   | True    |         3585 |              4 |                  3 |                   0 |       nan |             1      |       71.32   |
| inrc2_30n_28d | agent_no_rag | single_sick         |     42 | 2_reroster | feasible   | True    |         3440 |              3 |                  3 |                   0 |       116 |             1      |       67.47   |
| inrc2_30n_28d | greedy       | single_sick         |     42 | 1_initial  | feasible   | False   |        28005 |             11 |                  6 |                 157 |       nan |             0      |        0.0052 |
| inrc2_40n_28d | oracle       | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         3115 |              9 |                  5 |                   7 |       nan |           nan      |       60.7941 |
| inrc2_40n_28d | oracle       | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |           nan      |        0.7529 |
| inrc2_40n_28d | agent        | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         4785 |              2 |                  3 |                   2 |       nan |             1      |       72.28   |
| inrc2_40n_28d | agent        | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |             1      |        6.42   |
| inrc2_40n_28d | agent_no_rag | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         4480 |              5 |                  3 |                   0 |       nan |             1      |       73.27   |
| inrc2_40n_28d | agent_no_rag | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |             1      |        5.25   |
| inrc2_40n_28d | greedy       | infeasible_shortage |     42 | 1_initial  | feasible   | False   |        52700 |              7 |                  5 |                 223 |       nan |             0      |        0.0046 |
| inrc2_40n_28d | oracle       | single_sick         |     42 | 1_initial  | feasible   | True    |         3115 |              9 |                  5 |                   7 |       nan |           nan      |       60.7941 |
| inrc2_40n_28d | oracle       | single_sick         |     42 | 2_reroster | feasible   | True    |         2930 |             10 |                  5 |                   7 |        45 |           nan      |       60.7557 |
| inrc2_40n_28d | agent        | single_sick         |     42 | 1_initial  | feasible   | True    |         4990 |              3 |                  3 |                   3 |       nan |             1      |       75.67   |
| inrc2_40n_28d | agent        | single_sick         |     42 | 2_reroster | feasible   | True    |         4850 |              3 |                  3 |                   3 |        99 |             1      |       67.25   |
| inrc2_40n_28d | agent_no_rag | single_sick         |     42 | 1_initial  | feasible   | True    |         4995 |              3 |                  3 |                   1 |       nan |             1      |       74.85   |
| inrc2_40n_28d | agent_no_rag | single_sick         |     42 | 2_reroster | feasible   | True    |         4540 |              3 |                  3 |                   1 |       144 |             1      |       65.86   |
| inrc2_40n_28d | greedy       | single_sick         |     42 | 1_initial  | feasible   | False   |        52700 |              7 |                  5 |                 223 |       nan |             0      |        0.0046 |
| inrc2_50n_28d | oracle       | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         4105 |             12 |                  5 |                  23 |       nan |           nan      |       61.3469 |
| inrc2_50n_28d | oracle       | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |           nan      |        0.9963 |
| inrc2_50n_28d | agent        | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         5595 |              5 |                  3 |                   1 |       nan |             1      |       75.79   |
| inrc2_50n_28d | agent        | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |             1      |        6.17   |
| inrc2_50n_28d | agent_no_rag | infeasible_shortage |     42 | 1_initial  | feasible   | True    |         5695 |              6 |                  3 |                   2 |       nan |             1      |       76.91   |
| inrc2_50n_28d | agent_no_rag | infeasible_shortage |     42 | 2_reroster | infeasible | False   |          nan |            nan |                nan |                 nan |       nan |             1      |        4.66   |
| inrc2_50n_28d | greedy       | infeasible_shortage |     42 | 1_initial  | feasible   | False   |        58040 |             12 |                  5 |                 259 |       nan |             0      |        0.0065 |
| inrc2_50n_28d | oracle       | single_sick         |     42 | 1_initial  | feasible   | True    |         4105 |             12 |                  5 |                  23 |       nan |           nan      |       61.3469 |
| inrc2_50n_28d | oracle       | single_sick         |     42 | 2_reroster | feasible   | True    |         3925 |             12 |                  5 |                  23 |        73 |           nan      |       60.9613 |
| inrc2_50n_28d | agent        | single_sick         |     42 | 1_initial  | feasible   | True    |         5150 |              6 |                  3 |                   1 |       nan |             1      |       78.6    |
| inrc2_50n_28d | agent        | single_sick         |     42 | 2_reroster | feasible   | True    |         5105 |              4 |                  3 |                   0 |       210 |             1      |       64.87   |
| inrc2_50n_28d | agent_no_rag | single_sick         |     42 | 1_initial  | feasible   | True    |         4990 |              6 |                  3 |                   0 |       nan |             1      |       78.06   |
| inrc2_50n_28d | agent_no_rag | single_sick         |     42 | 2_reroster | feasible   | True    |         4835 |              4 |                  3 |                   0 |       136 |             1      |       65.58   |
| inrc2_50n_28d | greedy       | single_sick         |     42 | 1_initial  | feasible   | False   |        58040 |             12 |                  5 |                 259 |       nan |             0      |        0.0065 |
