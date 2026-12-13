# soospick Unified 3-Axis Benchmark Report

## Axis 1: Schedule Quality & Rerostering

# INRC-II 2-Stage Benchmark Summary

## Aggregate by Runner

| Runner         | S1 Valid   | S1 Avg Soft   | S1 Gap %   | S2 Normal Valid   | S2 Avg Gold Obj   | S2 Gap % (Same Base)   | S2 Avg Changes   | S2 Infeasible   | Parse Exact   |   Avg Time (s) |   Avg Tokens |
|:---------------|:-----------|:--------------|:-----------|:------------------|:------------------|:-----------------------|:-----------------|:----------------|:--------------|---------------:|-------------:|
| oracle         | 4/4        | 2655.0        | 0.00%      | 3/3               | 2766.7            | 0.00%                  | 18.0             | 1/1             | -             |         53.147 |            0 |
| agent          | 1/4        | 3680.0        | 38.61%     | 1/1               | 4020.0            | 8.50%                  | 99.0             | 0/0             | 0.981         |         36.962 |        11827 |
| agent_no_rag   | 4/4        | 3663.8        | 38.00%     | 3/3               | 4126.7            | 18.22%                 | 92.3             | 1/1             | 1.000         |         63.008 |         5993 |
| agent_no_retry | 4/4        | 3731.2        | 40.54%     | 1/3               | 4115.0            | 14.46%                 | 141.0            | 1/1             | 0.992         |         46.65  |         8739 |
| llm_only       | 0/4        | -             | -          | 0/0               | -                 | -                      | -                | 0/0             | 0.000         |          8.059 |         5274 |
| greedy         | 0/4        | 28005.0       | -          | 0/0               | -                 | -                      | -                | 0/0             | 0.000         |          0.005 |            0 |


## Aggregate by Runner & Instance

| Runner         | Instance      | S1 Valid   | S1 Avg Soft   | S2 Normal Valid   | S2 Avg Changes   | S2 Infeasible   |   Avg Time (s) |
|:---------------|:--------------|:-----------|:--------------|:------------------|:-----------------|:----------------|---------------:|
| oracle         | inrc2_30n_28d | 4/4        | 2655.0        | 3/3               | 18.0             | 1/1             |         53.147 |
| agent          | inrc2_30n_28d | 1/4        | 3680.0        | 1/1               | 99.0             | 0/0             |         36.962 |
| agent_no_rag   | inrc2_30n_28d | 4/4        | 3663.8        | 3/3               | 92.3             | 1/1             |         63.008 |
| agent_no_retry | inrc2_30n_28d | 4/4        | 3731.2        | 1/3               | 141.0            | 1/1             |         46.65  |
| llm_only       | inrc2_30n_28d | 0/4        | -             | 0/0               | -                | 0/0             |          8.059 |
| greedy         | inrc2_30n_28d | 0/4        | 28005.0       | 0/0               | -                | 0/0             |          0.005 |


## Realistic Schedule Quality (Stage 1 Avg)

| Runner         | Valid S1   | Night Std   | Night Spread (Max-Min)   | Max Consec Night   | N->1OFF->E/D   | 1-Day OFF   |
|:---------------|:-----------|:------------|:-------------------------|:-------------------|:---------------|:------------|
| oracle         | 4/4        | 3.22        | 8.0                      | 5.0                | 0.0            | 7.0         |
| agent          | 1/4        | 1.36        | 2.0                      | 3.0                | 0.0            | 3.0         |
| agent_no_rag   | 4/4        | 1.92        | 3.5                      | 3.0                | 0.0            | 1.5         |
| agent_no_retry | 4/4        | 2.02        | 2.8                      | 3.0                | 0.0            | 1.5         |
| llm_only       | 0/4        | -           | -                        | -                  | -              | -           |
| greedy         | 0/4        | -           | -                        | -                  | -              | -           |


## Per-Case Results

| runner         | instance      | scenario            |   seed | stage      | as_of      | status     | valid   | eval_matches_gold   |   hard_errors |   soft_total |   gold_objective |   gap_pct |   changes |   parse_exact_rate |   elapsed_sec |
|:---------------|:--------------|:--------------------|-------:|:-----------|:-----------|:-----------|:--------|:--------------------|--------------:|-------------:|-----------------:|----------:|----------:|-------------------:|--------------:|
| oracle         | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         2565 |             2685 |      0    |        24 |           nan      |       60.7931 |
| agent          | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | error      | False   |                     |           nan |          nan |              nan |    nan    |       nan |             0.9677 |       15.23   |
| agent_no_rag   | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3585 |             3585 |     35.03 |       nan |             1      |       71.32   |
| agent_no_rag   | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         3440 |             4020 |     21.45 |       116 |             1      |       67.47   |
| agent_no_retry | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3850 |             3850 |     45.01 |       nan |             1      |       73.62   |
| agent_no_retry | inrc2_30n_28d | single_sick         |     42 | 2_reroster | 2027-02-13 | error      | False   |                     |           nan |          nan |              nan |    nan    |       nan |             0.9688 |        2.4    |
| llm_only       | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                     |             1 |          nan |              nan |    nan    |       nan |             0      |        7.5479 |
| greedy         | inrc2_30n_28d | single_sick         |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |
| oracle         | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         2800 |             2895 |      0    |        19 |           nan      |       60.6008 |
| agent          | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | error      | False   |                     |           nan |          nan |              nan |    nan    |       nan |             0.9677 |       14.87   |
| agent_no_rag   | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3680 |             3680 |     38.61 |       nan |             1      |       76.07   |
| agent_no_rag   | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         3575 |             3940 |     11.77 |        73 |             1      |       65.4    |
| agent_no_retry | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3845 |             3845 |     44.82 |       nan |             1      |       75.13   |
| agent_no_retry | inrc2_30n_28d | advance_notice      |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         3410 |             4115 |     14.46 |       141 |             1      |       65.36   |
| llm_only       | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                     |             1 |          nan |              nan |    nan    |       nan |             0      |        9.4648 |
| greedy         | inrc2_30n_28d | advance_notice      |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |
| oracle         | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         2665 |             2720 |      0    |        11 |           nan      |       60.6032 |
| agent          | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3680 |             3680 |     38.61 |       nan |             1      |       74.2    |
| agent          | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         3525 |             4020 |      8.5  |        99 |             1      |       68.3    |
| agent_no_rag   | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3770 |             3770 |     42    |       nan |             1      |       73.71   |
| agent_no_rag   | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | feasible   | True    | True                |             0 |         3980 |             4420 |     21.43 |        88 |             1      |       68.1    |
| agent_no_retry | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3610 |             3610 |     35.97 |       nan |             1      |       71.96   |
| agent_no_retry | inrc2_30n_28d | compound_disruption |     42 | 2_reroster | 2027-02-13 | error      | False   |                     |           nan |          nan |              nan |    nan    |       nan |             0.9697 |        6.76   |
| llm_only       | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                     |             1 |          nan |              nan |    nan    |       nan |             0      |        7.4028 |
| greedy         | inrc2_30n_28d | compound_disruption |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |
| oracle         | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         2655 |             2655 |      0    |       nan |           nan      |       60.6525 |
| oracle         | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                     |           nan |          nan |              nan |    nan    |       nan |           nan      |        0.5706 |
| agent          | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | error      | False   |                     |           nan |          nan |              nan |    nan    |       nan |             0.9677 |       12.21   |
| agent_no_rag   | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3620 |             3620 |     36.35 |       nan |             1      |       76.43   |
| agent_no_rag   | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                     |           nan |          nan |              nan |    nan    |       nan |             1      |        5.56   |
| agent_no_retry | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | True    | True                |             0 |         3620 |             3620 |     36.35 |       nan |             1      |       73.27   |
| agent_no_retry | inrc2_30n_28d | infeasible_shortage |     42 | 2_reroster | 2027-02-08 | infeasible | False   |                     |           nan |          nan |              nan |    nan    |       nan |             1      |        4.7    |
| llm_only       | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | infeasible | False   |                     |             1 |          nan |              nan |    nan    |       nan |             0      |        7.8188 |
| greedy         | inrc2_30n_28d | infeasible_shortage |     42 | 1_initial  | 2027-02-01 | feasible   | False   | True                |             1 |        28005 |            28005 |    nan    |       nan |             0      |        0.0052 |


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


## Axis 3: RAG Retrieval & E2E Grounding

# Axis 3: RAG Retrieval & End-to-End Grounding Benchmark

## Level A: Standalone Retrieval & Context (`rag/evaluation_queries_v3.json`)

| method   |   k | stage          |   questions |   grounded |    hit |   evidence_recall |    mrr |   precision |   all_required |   ungrounded_no_cand |   mean_retrieval_ms |
|:---------|----:|:---------------|------------:|-----------:|-------:|------------------:|-------:|------------:|---------------:|---------------------:|--------------------:|
| sparse   |   1 | retrieval_only |          30 |         27 | 0.6667 |            0.4753 | 0.6667 |      0.6667 |         0.2963 |               0.3333 |                0.22 |
| sparse   |   1 | context_single |          30 |         27 | 0.8148 |            0.5679 | 0.1793 |      0.0795 |         0.3333 |               0.3333 |                0.19 |
| sparse   |   1 | context_multi  |          30 |         27 | 0.8519 |            0.716  | 0.1827 |      0.1048 |         0.5556 |               0.3333 |                0.23 |
| sparse   |   3 | retrieval_only |          30 |         27 | 0.7778 |            0.6543 | 0.7222 |      0.3333 |         0.5185 |               0.3333 |                0.2  |
| sparse   |   3 | context_single |          30 |         27 | 0.8889 |            0.7469 | 0.1855 |      0.0941 |         0.5926 |               0.3333 |                0.2  |
| sparse   |   3 | context_multi  |          30 |         27 | 0.9259 |            0.821  | 0.1886 |      0.0999 |         0.7037 |               0.3333 |                0.22 |
| sparse   |   5 | retrieval_only |          30 |         27 | 0.8889 |            0.7654 | 0.7481 |      0.2296 |         0.6296 |               0.3333 |                0.19 |
| sparse   |   5 | context_single |          30 |         27 | 0.963  |            0.8395 | 0.1906 |      0.0912 |         0.7037 |               0.3333 |                0.19 |
| sparse   |   5 | context_multi  |          30 |         27 | 1      |            0.9259 | 0.1937 |      0.0977 |         0.8519 |               0.3333 |                0.24 |
| sparse   |  10 | retrieval_only |          30 |         27 | 1      |            0.9198 | 0.7634 |      0.1481 |         0.8519 |               0.3333 |                0.21 |
| sparse   |  10 | context_single |          30 |         27 | 1      |            0.9568 | 0.1928 |      0.0861 |         0.9259 |               0.3333 |                0.2  |
| sparse   |  10 | context_multi  |          30 |         27 | 1      |            0.9815 | 0.1937 |      0.0769 |         0.963  |               0.3333 |                0.24 |


## Level B: End-to-End Agent RAG Grounding (`inrc2_30n_28d`, seed=42)

| scenario            | mode   | agent_status   | gold_chunks            | gold_hits      |   retrieved_count |   scenario_context_recall |   core_rule_coverage |   cited_count |   citation_faithfulness |   citation_hallucination_rate |
|:--------------------|:-------|:---------------|:-----------------------|:---------------|------------------:|--------------------------:|---------------------:|--------------:|------------------------:|------------------------------:|
| single_sick         | live   | error          | NRRP-01|NRRP-07        |                |                 7 |                    0      |                    0 |             0 |                       1 |                             0 |
| advance_notice      | live   | feasible       | NRRP-02|NRRP-09        | NRRP-02        |                24 |                    0.5    |                    1 |            15 |                       1 |                             0 |
| compound_disruption | live   | feasible       | NRRP-04|NRRP-10|REQ-06 | NRRP-04|REQ-06 |                25 |                    0.6667 |                    1 |             9 |                       1 |                             0 |
| infeasible_shortage | live   | error          | NRRP-06|NRRP-11        |                |                 7 |                    0      |                    0 |             0 |                       1 |                             0 |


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

| Runner         |   S1 Invalid |   S2 Normal Invalid |   Infeasible Missed |   NL Parse < 1.0 |   Gold Mismatch |   Timeouts/Errors |
|:---------------|-------------:|--------------------:|--------------------:|-----------------:|----------------:|------------------:|
| oracle         |            0 |                   0 |                   0 |                0 |               0 |                 0 |
| agent          |            3 |                   0 |                   0 |                3 |               0 |                 3 |
| agent_no_rag   |            0 |                   0 |                   0 |                0 |               0 |                 0 |
| agent_no_retry |            0 |                   2 |                   0 |                2 |               0 |                 2 |
| llm_only       |            4 |                   0 |                   0 |                4 |               0 |                 0 |
| greedy         |            4 |                   0 |                   0 |                4 |               0 |                 0 |


## Sample Failure Details

- **agent** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage1]: status=`error`, valid=`False`, hard_errors=`[]`, msg='필수 요청을 해석하지 못했습니다: R030(2월 25일에 피하고 싶은 ‘Day’는 Early와 Day 중 어느 근무를 뜻하나요?)'
- **agent_no_retry** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage2]: status=`error`, valid=`False`, hard_errors=`[]`, msg='필수 요청을 해석하지 못했습니다: E001(13일 병가가 승인된 상태인가요?)'
- **llm_only** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage1]: status=`infeasible`, valid=`False`, hard_errors=`['missing_assignments']`, msg='Direct LLM generation'
- **greedy** | `inrc2_30n_28d` / `single_sick` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **agent** | `inrc2_30n_28d` / `advance_notice` (seed=42) [stage1]: status=`error`, valid=`False`, hard_errors=`[]`, msg='필수 요청을 해석하지 못했습니다: R030(2월 25일에 피하고 싶은 Day 근무는 Early와 Day 중 어느 근무조인가요?)'
- **llm_only** | `inrc2_30n_28d` / `advance_notice` (seed=42) [stage1]: status=`infeasible`, valid=`False`, hard_errors=`['missing_assignments']`, msg='Direct LLM generation'
- **greedy** | `inrc2_30n_28d` / `advance_notice` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **agent_no_retry** | `inrc2_30n_28d` / `compound_disruption` (seed=42) [stage2]: status=`error`, valid=`False`, hard_errors=`[]`, msg='필수 요청을 해석하지 못했습니다: E001(긴급 휴가가 승인된 상태인가요?)'
- **llm_only** | `inrc2_30n_28d` / `compound_disruption` (seed=42) [stage1]: status=`infeasible`, valid=`False`, hard_errors=`['missing_assignments']`, msg='Direct LLM generation'
- **greedy** | `inrc2_30n_28d` / `compound_disruption` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
- **agent** | `inrc2_30n_28d` / `infeasible_shortage` (seed=42) [stage1]: status=`error`, valid=`False`, hard_errors=`[]`, msg='필수 요청을 해석하지 못했습니다: R030(2월 25일에 피하고 싶은 근무는 Early와 Day 중 어느 쪽인가요?)'
- **llm_only** | `inrc2_30n_28d` / `infeasible_shortage` (seed=42) [stage1]: status=`infeasible`, valid=`False`, hard_errors=`['missing_assignments']`, msg='Direct LLM generation'
- **greedy** | `inrc2_30n_28d` / `infeasible_shortage` (seed=42) [stage1]: status=`feasible`, valid=`False`, hard_errors=`['understaffed']`, msg='Greedy heuristic baseline (no MILP optimization or NL request parsing).'
