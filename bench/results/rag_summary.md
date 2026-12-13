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
