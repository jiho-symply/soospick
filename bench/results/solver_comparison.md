# Solver Backend Comparison (Stage 1 Initial Rostering)

| instance      |   n_nurses | solver   |   n_vars |   n_rows | status   | valid   |   hard_errors |   soft_total |   solve_sec |
|:--------------|-----------:|:---------|---------:|---------:|:---------|:--------|--------------:|-------------:|------------:|
| inrc2_30n_28d |         30 | cpsat    |     9808 |    19781 | FEASIBLE | True    |             0 |         2680 |      15.428 |
| inrc2_30n_28d |         30 | gurobi   |     9808 |    19781 | FEASIBLE | True    |             0 |         3085 |      15.12  |
| inrc2_40n_28d |         40 | cpsat    |    12928 |    27310 | FEASIBLE | True    |             0 |         2590 |      15.725 |
| inrc2_40n_28d |         40 | gurobi   |    12928 |    27310 | FEASIBLE | True    |             0 |         5600 |      15.168 |
| inrc2_50n_28d |         50 | cpsat    |    15936 |    33419 | FEASIBLE | True    |             0 |         3390 |      15.692 |
| inrc2_50n_28d |         50 | gurobi   |    15936 |    33419 | FEASIBLE | True    |             0 |        50455 |      15.204 |
