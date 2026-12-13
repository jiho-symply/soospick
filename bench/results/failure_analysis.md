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
