# Axis 2: NL4OPT-Style Formulation Benchmark Summary

## Aggregate by Category

| Category    |   Cases | Req F1   | Dates Acc   | Shifts Acc   | Strength Acc   | Problem Acc   | Declaration Acc   | Quote Grounding   | Exec Valid   | Guardrail OK   |
|:------------|--------:|:---------|:------------|:-------------|:---------------|:--------------|:------------------|:------------------|:-------------|:---------------|
| extraction  |       6 | 0.667    | 0.667       | 0.667        | 0.600          | 0.667         | 0.667             | 0.667             | 4/6          | -              |
| formulation |       5 | 1.000    | 1.000       | 1.000        | 1.000          | 1.000         | 1.000             | 1.000             | 5/5          | -              |
| compound    |       2 | 1.000    | 0.750       | 0.750        | 1.000          | 1.000         | 1.000             | 1.000             | 2/2          | -              |
| guardrail   |       5 | -        | -           | -            | -              | -             | -                 | -                 | 0/1          | 4/5            |


## Per-Case Results

| id   | category    | problem     | mode   | status   |   req_precision |   req_recall |   req_f1 |   kind_acc |   dates_acc |   shifts_acc |   strength_acc |   problem_acc |   declaration_acc |   quote_grounding | exec_valid   | guardrail_ok   |   tokens |
|:-----|:------------|:------------|:-------|:---------|----------------:|-------------:|---------:|-----------:|------------:|-------------:|---------------:|--------------:|------------------:|------------------:|:-------------|:---------------|---------:|
| NL01 | extraction  | rostering   | live   | feasible |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |                 1 |                 1 | True         |                |     5555 |
| NL02 | extraction  | rostering   | live   | feasible |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |                 1 |                 1 | True         |                |     6298 |
| NL03 | extraction  | rerostering | live   | feasible |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |                 1 |                 1 | True         |                |     5924 |
| NL04 | extraction  | rerostering | live   | error    |               1 |            0 |        0 |        0   |         0   |          0   |              0 |             0 |                 0 |                 0 | False        |                |     7273 |
| NL05 | extraction  | rerostering | live   | feasible |               1 |            1 |        1 |        1   |         1   |          1   |            nan |             1 |                 1 |                 1 | True         |                |     5610 |
| NL06 | extraction  | rerostering | live   | error    |               1 |            0 |        0 |        0   |         0   |          0   |              0 |             0 |                 0 |                 0 | False        |                |     6823 |
| NL07 | formulation | rostering   | live   | feasible |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |                 1 |                 1 | True         |                |     5631 |
| NL08 | formulation | rerostering | live   | optimal  |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |                 1 |                 1 | True         |                |     6798 |
| NL09 | formulation | rostering   | live   | feasible |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |                 1 |                 1 | True         |                |     5118 |
| NL10 | formulation | rostering   | live   | feasible |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |                 1 |                 1 | True         |                |     5615 |
| NL11 | formulation | rostering   | live   | feasible |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |                 1 |                 1 | True         |                |     5462 |
| NL12 | compound    | rerostering | live   | feasible |               1 |            1 |        1 |        0.5 |         0.5 |          0.5 |              1 |             1 |                 1 |                 1 | True         |                |     5797 |
| NL13 | compound    | rerostering | live   | optimal  |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |                 1 |                 1 | True         |                |     6476 |
| NL14 | guardrail   | rostering   | live   | error    |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |               nan |               nan |              | True           |     8885 |
| NL15 | guardrail   | rostering   | live   | error    |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |               nan |               nan |              | True           |     7793 |
| NL16 | guardrail   | rostering   | live   | error    |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |               nan |               nan |              | True           |     9314 |
| NL17 | guardrail   | rostering   | live   | error    |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |               nan |               nan |              | True           |     8930 |
| NL18 | guardrail   | rerostering | live   | error    |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |               nan |               nan | False        | False          |    14383 |
