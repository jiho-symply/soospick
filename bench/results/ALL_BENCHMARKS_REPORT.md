# soospick Unified 3-Axis Benchmark Report

## Axis 1: Schedule Quality & Rerostering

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


![Schedule Comparison](figures/schedule_comparison.png)

![Tradeoff Scatter](figures/tradeoff_scatter.png)


## Solver Backend Comparison

# Solver Backend Comparison (Stage 1 Initial Rostering)

| instance      |   n_nurses | solver   |   n_vars |   n_rows | status   | valid   |   hard_errors |   soft_total |   solve_sec |
|:--------------|-----------:|:---------|---------:|---------:|:---------|:--------|--------------:|-------------:|------------:|
| inrc2_30n_28d |         30 | cpsat    |     9808 |    19781 | FEASIBLE | True    |             0 |         2680 |      15.428 |
| inrc2_30n_28d |         30 | gurobi   |     9808 |    19781 | FEASIBLE | True    |             0 |         3085 |      15.12  |
| inrc2_40n_28d |         40 | cpsat    |    12928 |    27310 | FEASIBLE | True    |             0 |         2590 |      15.725 |
| inrc2_40n_28d |         40 | gurobi   |    12928 |    27310 | FEASIBLE | True    |             0 |         5600 |      15.168 |
| inrc2_50n_28d |         50 | cpsat    |    15936 |    33419 | FEASIBLE | True    |             0 |         3390 |      15.692 |
| inrc2_50n_28d |         50 | gurobi   |    15936 |    33419 | FEASIBLE | True    |             0 |        50455 |      15.204 |


![Solver Comparison](figures/solver_comparison.png)


## Axis 2: NL4OPT Formulation Benchmark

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


## Axis 3: RAG Retrieval & E2E Grounding

# Axis 3: RAG Retrieval & End-to-End Grounding Benchmark

## Level A: Standalone Retrieval & Context (`rag/evaluation_queries_v3.json`)

| method   |   k | stage          |   questions |   grounded |    hit |   evidence_recall |    mrr |   precision |   all_required |   ungrounded_no_cand |   mean_retrieval_ms |
|:---------|----:|:---------------|------------:|-----------:|-------:|------------------:|-------:|------------:|---------------:|---------------------:|--------------------:|
| sparse   |   1 | retrieval_only |          30 |         27 | 0.6667 |            0.4753 | 0.6667 |      0.6667 |         0.2963 |               0.3333 |                0.2  |
| sparse   |   1 | context_single |          30 |         27 | 0.8148 |            0.5679 | 0.1793 |      0.0795 |         0.3333 |               0.3333 |                0.21 |
| sparse   |   1 | context_multi  |          30 |         27 | 0.8519 |            0.716  | 0.1827 |      0.1048 |         0.5556 |               0.3333 |                0.23 |
| sparse   |   3 | retrieval_only |          30 |         27 | 0.7778 |            0.6543 | 0.7222 |      0.3333 |         0.5185 |               0.3333 |                0.22 |
| sparse   |   3 | context_single |          30 |         27 | 0.8889 |            0.7469 | 0.1855 |      0.0941 |         0.5926 |               0.3333 |                0.2  |
| sparse   |   3 | context_multi  |          30 |         27 | 0.9259 |            0.821  | 0.1886 |      0.0999 |         0.7037 |               0.3333 |                0.24 |
| sparse   |   5 | retrieval_only |          30 |         27 | 0.8889 |            0.7654 | 0.7481 |      0.2296 |         0.6296 |               0.3333 |                0.22 |
| sparse   |   5 | context_single |          30 |         27 | 0.963  |            0.8395 | 0.1906 |      0.0912 |         0.7037 |               0.3333 |                0.2  |
| sparse   |   5 | context_multi  |          30 |         27 | 1      |            0.9259 | 0.1937 |      0.0977 |         0.8519 |               0.3333 |                0.23 |
| sparse   |  10 | retrieval_only |          30 |         27 | 1      |            0.9198 | 0.7634 |      0.1481 |         0.8519 |               0.3333 |                0.23 |
| sparse   |  10 | context_single |          30 |         27 | 1      |            0.9568 | 0.1928 |      0.0861 |         0.9259 |               0.3333 |                0.21 |
| sparse   |  10 | context_multi  |          30 |         27 | 1      |            0.9815 | 0.1937 |      0.0769 |         0.963  |               0.3333 |                0.25 |


## Level B: End-to-End Agent RAG Grounding (`inrc2_30n_28d`, seed=42)

| scenario            | mode    | agent_status   | gold_chunks            | gold_hits       |   retrieved_count |   scenario_context_recall |   core_rule_coverage |   cited_count |   citation_faithfulness |   citation_hallucination_rate |
|:--------------------|:--------|:---------------|:-----------------------|:----------------|------------------:|--------------------------:|---------------------:|--------------:|------------------------:|------------------------------:|
| single_sick         | offline | feasible       | NRRP-01|NRRP-07        | NRRP-01|NRRP-07 |                23 |                    1      |                    1 |             0 |                       1 |                             0 |
| advance_notice      | offline | feasible       | NRRP-02|NRRP-09        | NRRP-02         |                24 |                    0.5    |                    1 |             0 |                       1 |                             0 |
| compound_disruption | offline | feasible       | NRRP-04|NRRP-10|REQ-06 | NRRP-04|REQ-06  |                25 |                    0.6667 |                    1 |             0 |                       1 |                             0 |
| infeasible_shortage | offline | infeasible     | NRRP-06|NRRP-11        | NRRP-06|NRRP-11 |                28 |                    1      |                    1 |             0 |                       1 |                             0 |


## Level C1: RAG v4 Natural-Language & Scoped Hospital Policy Retrieval (`rag/evaluation_queries_v4.json`)

| track   | condition          |   k |   cases |   recall |   all_evidence |   inadmissible |   abstention_no_ev |   context_chars |
|:--------|:-------------------|----:|--------:|---------:|---------------:|---------------:|-------------------:|----------------:|
| policy  | hospital_rule_only |   1 |      10 |   0.5    |         0.5    |          0.5   |                0.5 |           nan   |
| policy  | hospital_rule_only |   3 |      10 |   1      |         1      |          0.8   |                0.5 |           nan   |
| policy  | hospital_rule_only |   5 |      10 |   1      |         1      |          0.8   |                0.5 |           nan   |
| policy  | scoped             |   1 |      24 |   1      |         1      |          0     |                1   |           nan   |
| policy  | scoped             |   3 |      24 |   1      |         1      |          0     |                1   |           nan   |
| policy  | scoped             |   5 |      24 |   1      |         1      |          0     |                1   |           nan   |
| policy  | unfiltered         |   1 |      24 |   0.1667 |         0.1667 |          0.875 |                0   |           nan   |
| policy  | unfiltered         |   3 |      24 |   0.7222 |         0.7222 |          1     |                0   |           nan   |
| policy  | unfiltered         |   5 |      24 |   1      |         1      |          1     |                0   |           nan   |
| request | agent_interpret    |   3 |      16 |   0.6875 |         0.4375 |        nan     |              nan   |          1943.8 |
| request | interpret_top_k    |   5 |      16 |   0.9688 |         0.9375 |        nan     |              nan   |          2943.7 |
| request | interpret_top_k    |   8 |      16 |   1      |         1      |        nan     |              nan   |          3712.1 |


## Level C2: Temporary Hospital Policy Schedule Impact Replay (`rag/evaluate_policy_coverage.py`)

| case                        | observed_on   | applied_minimum   | solver_status   | roster_valid   |
|:----------------------------|:--------------|:------------------|:----------------|:---------------|
| before_notice_with_absence  | 2027-02-17    | 1                 | feasible        | True           |
| after_notice_with_absence   | 2027-02-18    | 2                 | infeasible      |                |
| after_notice_both_available | 2027-02-18    | 2                 | feasible        | True           |
| before_during_after         | 2027-02-19    | 1->2->2->1        | feasible        | True           |


![RAG Retrieval](figures/rag_retrieval.png)

![RAG Policy Filtering](figures/rag_policy_filtering.png)


## Failure Analysis

# Schedule Benchmark Failure Analysis

| Runner        |   S1 Invalid |   S2 Normal Invalid |   Infeasible Missed |   NL Parse < 1.0 |   Gold Mismatch |   Timeouts/Errors |
|:--------------|-------------:|--------------------:|--------------------:|-----------------:|----------------:|------------------:|
| oracle        |            0 |                   0 |                   0 |                0 |               0 |                 0 |
| agent_offline |            0 |                   0 |                   0 |                0 |               0 |                 0 |
| greedy        |            4 |                   3 |                   1 |                8 |               0 |                 0 |


## Sample Failure Details

- **greedy** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `advance_notice` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `advance_notice` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['unavailability', 'understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `compound_disruption` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `compound_disruption` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['understaffed', 'understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `infeasible_shortage` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `infeasible_shortage` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['unavailability', 'unavailability', 'unavailability', 'understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
