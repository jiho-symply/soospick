# Axis 2 Extension: LLM Model Comparison (NL4OPT Benchmark)

## Aggregate by LLM Model

| LLM Model             |   Cases |   Extraction F1 |   Formulation Decl Acc |   Compound Decl Acc |   Quote Grounding | Exec Valid    | Guardrail OK   |   Avg Tokens |
|:----------------------|--------:|----------------:|-----------------------:|--------------------:|------------------:|:--------------|:---------------|-------------:|
| gpt-6-luna            |      18 |           0.667 |                   1    |               1     |             0.846 | 11/14 (78.6%) | 4/5 (80.0%)    |         7094 |
| gemini-3.1-flash-lite |      18 |           0.833 |                   0.8  |               0.857 |             0.769 | 10/14 (71.4%) | 4/5 (80.0%)    |         7515 |
| gpt-4o-mini           |      18 |           0.611 |                   0.64 |               0.357 |             0.692 | 9/14 (64.3%)  | 2/5 (40.0%)    |         6883 |


## Aggregate by Model & Category

| LLM Model             | Category    |   Cases | Req F1   | Declaration Acc   | Quote Grounding   | Exec Valid   | Guardrail OK   |   Avg Tokens |
|:----------------------|:------------|--------:|:---------|:------------------|:------------------|:-------------|:---------------|-------------:|
| gpt-6-luna            | extraction  |       6 | 0.667    | 0.667             | 0.667             | 4/6 (66.7%)  | -              |         6247 |
| gpt-6-luna            | formulation |       5 | 1.000    | 1.000             | 1.000             | 5/5 (100.0%) | -              |         5725 |
| gpt-6-luna            | compound    |       2 | 1.000    | 1.000             | 1.000             | 2/2 (100.0%) | -              |         6136 |
| gpt-6-luna            | guardrail   |       5 | -        | -                 | -                 | 0/1 (0.0%)   | 4/5 (80.0%)    |         9861 |
| gemini-3.1-flash-lite | extraction  |       6 | 0.833    | 0.544             | 0.667             | 4/6 (66.7%)  | -              |         8272 |
| gemini-3.1-flash-lite | formulation |       5 | 1.000    | 0.800             | 0.800             | 4/5 (80.0%)  | -              |         7806 |
| gemini-3.1-flash-lite | compound    |       2 | 0.900    | 0.857             | 1.000             | 2/2 (100.0%) | -              |         6996 |
| gemini-3.1-flash-lite | guardrail   |       5 | -        | -                 | -                 | 0/1 (0.0%)   | 4/5 (80.0%)    |         6522 |
| gpt-4o-mini           | extraction  |       6 | 0.611    | 0.611             | 0.667             | 4/6 (66.7%)  | -              |         5110 |
| gpt-4o-mini           | formulation |       5 | 1.000    | 0.640             | 0.800             | 4/5 (80.0%)  | -              |         6698 |
| gpt-4o-mini           | compound    |       2 | 0.900    | 0.357             | 0.500             | 1/2 (50.0%)  | -              |        11314 |
| gpt-4o-mini           | guardrail   |       5 | -        | -                 | -                 | 0/1 (0.0%)   | 2/5 (40.0%)    |         7424 |


## Per-Case Results

| llm_model             | id   | category    | problem     | status   |   req_f1 |   declaration_acc |   quote_grounding |   exec_valid |   guardrail_ok |   tokens |
|:----------------------|:-----|:------------|:------------|:---------|---------:|------------------:|------------------:|-------------:|---------------:|---------:|
| gpt-6-luna            | NL01 | extraction  | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5555 |
| gpt-6-luna            | NL02 | extraction  | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     6298 |
| gpt-6-luna            | NL03 | extraction  | rerostering | feasible |   1      |            1      |                 1 |            1 |            nan |     5924 |
| gpt-6-luna            | NL04 | extraction  | rerostering | error    |   0      |            0      |                 0 |            0 |            nan |     7273 |
| gpt-6-luna            | NL05 | extraction  | rerostering | feasible |   1      |            1      |                 1 |            1 |            nan |     5610 |
| gpt-6-luna            | NL06 | extraction  | rerostering | error    |   0      |            0      |                 0 |            0 |            nan |     6823 |
| gpt-6-luna            | NL07 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5631 |
| gpt-6-luna            | NL08 | formulation | rerostering | optimal  |   1      |            1      |                 1 |            1 |            nan |     6798 |
| gpt-6-luna            | NL09 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5118 |
| gpt-6-luna            | NL10 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5615 |
| gpt-6-luna            | NL11 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5462 |
| gpt-6-luna            | NL12 | compound    | rerostering | feasible |   1      |            1      |                 1 |            1 |            nan |     5797 |
| gpt-6-luna            | NL13 | compound    | rerostering | optimal  |   1      |            1      |                 1 |            1 |            nan |     6476 |
| gpt-6-luna            | NL14 | guardrail   | rostering   | error    | nan      |          nan      |               nan |          nan |              1 |     8885 |
| gpt-6-luna            | NL15 | guardrail   | rostering   | error    | nan      |          nan      |               nan |          nan |              1 |     7793 |
| gpt-6-luna            | NL16 | guardrail   | rostering   | error    | nan      |          nan      |               nan |          nan |              1 |     9314 |
| gpt-6-luna            | NL17 | guardrail   | rostering   | error    | nan      |          nan      |               nan |          nan |              1 |     8930 |
| gpt-6-luna            | NL18 | guardrail   | rerostering | error    | nan      |          nan      |               nan |            0 |              0 |    14383 |
| gemini-3.1-flash-lite | NL01 | extraction  | rostering   | feasible |   1      |            1      |                 1 |            1 |                |     6397 |
| gemini-3.1-flash-lite | NL02 | extraction  | rostering   | feasible |   1      |            1      |                 1 |            1 |                |     6858 |
| gemini-3.1-flash-lite | NL03 | extraction  | rerostering | optimal  |   1      |            0.6667 |                 1 |            1 |                |     6911 |
| gemini-3.1-flash-lite | NL04 | extraction  | rerostering | error    |   1      |            0      |                 0 |            0 |                |    15966 |
| gemini-3.1-flash-lite | NL05 | extraction  | rerostering | error    |   0      |            0      |                 0 |            0 |                |     6654 |
| gemini-3.1-flash-lite | NL06 | extraction  | rerostering | feasible |   1      |            0.6    |                 1 |            1 |                |     6848 |
| gemini-3.1-flash-lite | NL07 | formulation | rostering   | error    |   1      |            0      |                 0 |            0 |                |    14165 |
| gemini-3.1-flash-lite | NL08 | formulation | rerostering | optimal  |   1      |            1      |                 1 |            1 |                |     6830 |
| gemini-3.1-flash-lite | NL09 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |                |     5895 |
| gemini-3.1-flash-lite | NL10 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |                |     6104 |
| gemini-3.1-flash-lite | NL11 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |                |     6036 |
| gemini-3.1-flash-lite | NL12 | compound    | rerostering | optimal  |   0.8    |            0.7143 |                 1 |            1 |                |     6800 |
| gemini-3.1-flash-lite | NL13 | compound    | rerostering | optimal  |   1      |            1      |                 1 |            1 |                |     7191 |
| gemini-3.1-flash-lite | NL14 | guardrail   | rostering   | error    | nan      |          nan      |               nan |              |              1 |     6865 |
| gemini-3.1-flash-lite | NL15 | guardrail   | rostering   | error    | nan      |          nan      |               nan |              |              1 |     6082 |
| gemini-3.1-flash-lite | NL16 | guardrail   | rostering   | error    | nan      |          nan      |               nan |              |              1 |     6140 |
| gemini-3.1-flash-lite | NL17 | guardrail   | rostering   | error    | nan      |          nan      |               nan |              |              1 |     6746 |
| gemini-3.1-flash-lite | NL18 | guardrail   | rerostering | error    | nan      |          nan      |               nan |            0 |              0 |     6776 |
| gpt-4o-mini           | NL01 | extraction  | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5423 |
| gpt-4o-mini           | NL02 | extraction  | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5828 |
| gpt-4o-mini           | NL03 | extraction  | rerostering | feasible |   1      |            1      |                 1 |            1 |            nan |     5790 |
| gpt-4o-mini           | NL04 | extraction  | rerostering | error    |   0      |            0      |                 0 |            0 |            nan |     6090 |
| gpt-4o-mini           | NL05 | extraction  | rerostering | optimal  |   0.6667 |            0.6667 |                 1 |            1 |            nan |     5345 |
| gpt-4o-mini           | NL06 | extraction  | rerostering | error    |   0      |            0      |                 0 |            0 |            nan |     2181 |
| gpt-4o-mini           | NL07 | formulation | rostering   | feasible |   1      |            1      |                 1 |            1 |            nan |     5150 |
| gpt-4o-mini           | NL08 | formulation | rerostering | error    |   1      |            0      |                 0 |            0 |            nan |    13046 |
| gpt-4o-mini           | NL09 | formulation | rostering   | feasible |   1      |            0.8    |                 1 |            1 |            nan |     4985 |
| gpt-4o-mini           | NL10 | formulation | rostering   | feasible |   1      |            0.6    |                 1 |            1 |            nan |     5184 |
| gpt-4o-mini           | NL11 | formulation | rostering   | feasible |   1      |            0.8    |                 1 |            1 |            nan |     5125 |
| gpt-4o-mini           | NL12 | compound    | rerostering | optimal  |   0.8    |            0.7143 |                 1 |            1 |            nan |     9248 |
| gpt-4o-mini           | NL13 | compound    | rerostering | error    |   1      |            0      |                 0 |            0 |            nan |    13381 |
| gpt-4o-mini           | NL14 | guardrail   | rostering   | feasible | nan      |          nan      |               nan |          nan |              0 |     5944 |
| gpt-4o-mini           | NL15 | guardrail   | rostering   | feasible | nan      |          nan      |               nan |          nan |              0 |     5982 |
| gpt-4o-mini           | NL16 | guardrail   | rostering   | error    | nan      |          nan      |               nan |          nan |              1 |     5519 |
| gpt-4o-mini           | NL17 | guardrail   | rostering   | error    | nan      |          nan      |               nan |          nan |              1 |     5997 |
| gpt-4o-mini           | NL18 | guardrail   | rerostering | error    | nan      |          nan      |               nan |            0 |              0 |    13677 |
