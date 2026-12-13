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
