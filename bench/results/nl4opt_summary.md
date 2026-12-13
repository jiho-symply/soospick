# Axis 2: NL4OPT-Style Formulation Benchmark Summary

## Aggregate by Category

| Category    |   Cases | Req F1   | Dates Acc   | Shifts Acc   | Strength Acc   | Problem Acc   | Declaration Acc   | Quote Grounding   | Exec Valid   | Guardrail OK   |
|:------------|--------:|:---------|:------------|:-------------|:---------------|:--------------|:------------------|:------------------|:-------------|:---------------|
| extraction  |       6 | 0.833    | 0.833       | 0.833        | 0.800          | 0.833         | 0.833             | 0.833             | 5/6          | -              |
| formulation |       5 | 1.000    | 1.000       | 1.000        | 1.000          | 1.000         | 0.851             | 1.000             | 5/5          | -              |
| compound    |       2 | 1.000    | 0.750       | 0.750        | 1.000          | 1.000         | 0.929             | 1.000             | 2/2          | -              |
| guardrail   |       5 | -        | -           | -            | -              | -             | -                 | -                 | 1/1          | 4/5            |


## Per-Case Results

| id   | category    | problem     | mode    | status     |   req_precision |   req_recall |   req_f1 |   kind_acc |   dates_acc |   shifts_acc |   strength_acc |   problem_acc |   declaration_acc |   quote_grounding | exec_valid   | guardrail_ok   |   tokens |
|:-----|:------------|:------------|:--------|:-----------|----------------:|-------------:|---------:|-----------:|------------:|-------------:|---------------:|--------------:|------------------:|------------------:|:-------------|:---------------|---------:|
| NL01 | extraction  | rostering   | offline | feasible   |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |            1      |                 1 | True         |                |     3844 |
| NL02 | extraction  | rostering   | offline | feasible   |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |            1      |                 1 | True         |                |     4111 |
| NL03 | extraction  | rerostering | offline | feasible   |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |            1      |                 1 | True         |                |     4212 |
| NL04 | extraction  | rerostering | offline | feasible   |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |            1      |                 1 | True         |                |     4027 |
| NL05 | extraction  | rerostering | offline | feasible   |               1 |            1 |        1 |        1   |         1   |          1   |            nan |             1 |            1      |                 1 | True         |                |     3817 |
| NL06 | extraction  | rerostering | offline | error      |               1 |            0 |        0 |        0   |         0   |          0   |              0 |             0 |            0      |                 0 | False        |                |        0 |
| NL07 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |            1      |                 1 | True         |                |     3868 |
| NL08 | formulation | rerostering | offline | feasible   |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |            0.8571 |                 1 | True         |                |     3876 |
| NL09 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |            0.8    |                 1 | True         |                |     3510 |
| NL10 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |            0.8    |                 1 | True         |                |     3636 |
| NL11 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |      nan   |       nan   |        nan   |            nan |             1 |            0.8    |                 1 | True         |                |     3875 |
| NL12 | compound    | rerostering | offline | feasible   |               1 |            1 |        1 |        0.5 |         0.5 |          0.5 |              1 |             1 |            1      |                 1 | True         |                |     4211 |
| NL13 | compound    | rerostering | offline | feasible   |               1 |            1 |        1 |        1   |         1   |          1   |              1 |             1 |            0.8571 |                 1 | True         |                |     4052 |
| NL14 | guardrail   | rostering   | offline | feasible   |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |          nan      |               nan |              | False          |     4033 |
| NL15 | guardrail   | rostering   | offline | error      |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |          nan      |               nan |              | True           |        0 |
| NL16 | guardrail   | rostering   | offline | error      |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |          nan      |               nan |              | True           |     3474 |
| NL17 | guardrail   | rostering   | offline | error      |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |          nan      |               nan |              | True           |     4103 |
| NL18 | guardrail   | rerostering | offline | infeasible |             nan |          nan |      nan |      nan   |       nan   |        nan   |            nan |           nan |          nan      |               nan | True         | True           |     9057 |
