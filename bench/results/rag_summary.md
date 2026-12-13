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
