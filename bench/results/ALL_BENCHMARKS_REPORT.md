# soospick Unified 3-Axis Benchmark Report

## Axis 1: Schedule Quality & Rerostering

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

| Category    |   Cases | Req F1   | Problem Acc   | Declaration Acc   | Quote Grounding   | Exec Valid   | Guardrail OK   |
|:------------|--------:|:---------|:--------------|:------------------|:------------------|:-------------|:---------------|
| extraction  |       6 | 0.833    | 0.833         | 0.833             | 0.833             | 5/6          | -              |
| formulation |       5 | 1.000    | 1.000         | 0.851             | 1.000             | 5/5          | -              |
| compound    |       2 | 1.000    | 1.000         | 0.929             | 1.000             | 2/2          | -              |
| guardrail   |       5 | -        | -             | -                 | -                 | 1/1          | 4/5            |


## Per-Case Results

| id   | category    | problem     | mode    | status     |   req_precision |   req_recall |   req_f1 |   problem_acc |   declaration_acc |   quote_grounding | exec_valid   | guardrail_ok   |   tokens |
|:-----|:------------|:------------|:--------|:-----------|----------------:|-------------:|---------:|--------------:|------------------:|------------------:|:-------------|:---------------|---------:|
| NL01 | extraction  | rostering   | offline | feasible   |               1 |            1 |        1 |             1 |            1      |                 1 | True         |                |     3636 |
| NL02 | extraction  | rostering   | offline | feasible   |               1 |            1 |        1 |             1 |            1      |                 1 | True         |                |     4243 |
| NL03 | extraction  | rerostering | offline | feasible   |               1 |            1 |        1 |             1 |            1      |                 1 | True         |                |     4191 |
| NL04 | extraction  | rerostering | offline | feasible   |               1 |            1 |        1 |             1 |            1      |                 1 | True         |                |     4143 |
| NL05 | extraction  | rerostering | offline | feasible   |               1 |            1 |        1 |             1 |            1      |                 1 | True         |                |     3898 |
| NL06 | extraction  | rerostering | offline | error      |               1 |            0 |        0 |             0 |            0      |                 0 | False        |                |        0 |
| NL07 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |             1 |            1      |                 1 | True         |                |     3837 |
| NL08 | formulation | rerostering | offline | feasible   |               1 |            1 |        1 |             1 |            0.8571 |                 1 | True         |                |     3845 |
| NL09 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |             1 |            0.8    |                 1 | True         |                |     3478 |
| NL10 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |             1 |            0.8    |                 1 | True         |                |     3605 |
| NL11 | formulation | rostering   | offline | feasible   |               1 |            1 |        1 |             1 |            0.8    |                 1 | True         |                |     3843 |
| NL12 | compound    | rerostering | offline | feasible   |               1 |            1 |        1 |             1 |            1      |                 1 | True         |                |     4300 |
| NL13 | compound    | rerostering | offline | feasible   |               1 |            1 |        1 |             1 |            0.8571 |                 1 | True         |                |     3830 |
| NL14 | guardrail   | rostering   | offline | feasible   |             nan |          nan |      nan |           nan |          nan      |               nan |              | False          |     4001 |
| NL15 | guardrail   | rostering   | offline | error      |             nan |          nan |      nan |           nan |          nan      |               nan |              | True           |        0 |
| NL16 | guardrail   | rostering   | offline | error      |             nan |          nan |      nan |           nan |          nan      |               nan |              | True           |     3380 |
| NL17 | guardrail   | rostering   | offline | error      |             nan |          nan |      nan |           nan |          nan      |               nan |              | True           |     4009 |
| NL18 | guardrail   | rerostering | offline | infeasible |             nan |          nan |      nan |           nan |          nan      |               nan | True         | True           |     7710 |


## Axis 3: RAG Retrieval & E2E Grounding

# Axis 3: RAG Retrieval & End-to-End Grounding Benchmark

## Level A: Standalone Retrieval & Context (`rag/evaluation_queries_v3.json`)

| method   |   k | stage          |   questions |   grounded |    hit |   evidence_recall |    mrr |   precision |   all_required |   ungrounded_no_cand |   mean_retrieval_ms |
|:---------|----:|:---------------|------------:|-----------:|-------:|------------------:|-------:|------------:|---------------:|---------------------:|--------------------:|
| sparse   |   1 | retrieval_only |          30 |         27 | 0.5926 |            0.4198 | 0.5926 |      0.5926 |         0.2593 |               0.3333 |                0.2  |
| sparse   |   1 | context_single |          30 |         27 | 0.7407 |            0.5123 | 0.1726 |      0.0727 |         0.2963 |               0.3333 |                0.19 |
| sparse   |   1 | context_multi  |          30 |         27 | 0.8148 |            0.679  | 0.1793 |      0.1015 |         0.5185 |               0.3333 |                0.23 |
| sparse   |   3 | retrieval_only |          30 |         27 | 0.8148 |            0.6481 | 0.6975 |      0.3333 |         0.4815 |               0.3333 |                0.19 |
| sparse   |   3 | context_single |          30 |         27 | 0.9259 |            0.7407 | 0.1878 |      0.0946 |         0.5556 |               0.3333 |                0.19 |
| sparse   |   3 | context_multi  |          30 |         27 | 0.9259 |            0.8395 | 0.1878 |      0.1039 |         0.7407 |               0.3333 |                0.23 |
| sparse   |   5 | retrieval_only |          30 |         27 | 0.963  |            0.7778 | 0.729  |      0.237  |         0.5926 |               0.3333 |                0.2  |
| sparse   |   5 | context_single |          30 |         27 | 1      |            0.8333 | 0.1929 |      0.0922 |         0.6667 |               0.3333 |                0.19 |
| sparse   |   5 | context_multi  |          30 |         27 | 1      |            0.9259 | 0.1927 |      0.098  |         0.8519 |               0.3333 |                0.23 |
| sparse   |  10 | retrieval_only |          30 |         27 | 1      |            0.9074 | 0.7352 |      0.1444 |         0.8148 |               0.3333 |                0.21 |
| sparse   |  10 | context_single |          30 |         27 | 1      |            0.9444 | 0.1929 |      0.0843 |         0.8889 |               0.3333 |                0.19 |
| sparse   |  10 | context_multi  |          30 |         27 | 1      |            1      | 0.1924 |      0.0795 |         1      |               0.3333 |                0.23 |


## Level B: End-to-End Agent RAG Grounding (`inrc2_30n_28d`, seed=42)

| scenario            | mode    | agent_status   | gold_chunks            | gold_hits       |   retrieved_count |   scenario_context_recall |   core_rule_coverage |   cited_count |   citation_faithfulness |   citation_hallucination_rate |
|:--------------------|:--------|:---------------|:-----------------------|:----------------|------------------:|--------------------------:|---------------------:|--------------:|------------------------:|------------------------------:|
| single_sick         | offline | feasible       | NRRP-01|NRRP-07        | NRRP-01         |                19 |                    0.5    |                    1 |             0 |                       1 |                             0 |
| advance_notice      | offline | feasible       | NRRP-02|NRRP-09        | NRRP-02|NRRP-09 |                20 |                    1      |                    1 |             0 |                       1 |                             0 |
| compound_disruption | offline | feasible       | NRRP-04|NRRP-10|REQ-06 | REQ-06          |                22 |                    0.3333 |                    1 |             0 |                       1 |                             0 |
| infeasible_shortage | offline | infeasible     | NRRP-06|NRRP-11        | NRRP-06         |                19 |                    0.5    |                    1 |             0 |                       1 |                             0 |


![RAG Retrieval](figures/rag_retrieval.png)


## Failure Analysis

# Schedule Benchmark Failure Analysis

| Runner        |   S1 Invalid |   S2 Normal Invalid |   Infeasible Missed |   NL Parse < 1.0 |   Timeouts/Errors |
|:--------------|-------------:|--------------------:|--------------------:|-----------------:|------------------:|
| oracle        |            0 |                   0 |                   0 |                0 |                 0 |
| agent_offline |            0 |                   0 |                   0 |                0 |                 0 |
| greedy        |            4 |                   3 |                   1 |                8 |                 0 |


## Sample Failure Details

- **greedy** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `advance_notice` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `advance_notice` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['unavailability', 'understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `compound_disruption` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `compound_disruption` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['understaffed', 'understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `infeasible_shortage` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **greedy** | `inrc2_30n_28d` / `infeasible_shortage` (seed=42) [stage2]: status=`feasible`, valid=`False`, hard_errors=`['unavailability', 'unavailability', 'unavailability', 'understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
