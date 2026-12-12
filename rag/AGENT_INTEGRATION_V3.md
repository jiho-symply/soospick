# Agent 연동 및 데이터 계약

`de547f5` 기준 `agent/`와 `solvers/`에는 README만 있고, `bench/`에 Agent 반환 계약과 Gurobi Oracle이 추가되었다. 아래는 RAG와 데이터 모듈에서 확인된 계약 및 호출 예시다.

1. 실행기는 `get_observation(...)`으로 월초 또는 관찰일까지 공개된 입력만 제공한다. 재편성 시 `current_roster`, `fixed_assignments`, `modifiable_dates`, `as_of`를 함께 사용한다. 평가용 해석과 미래 이벤트는 실행기/평가자만 사용한다.
2. Agent에서 관찰된 요구사항을 해석하고, 복합 요구를 서로 다른 쿼리로 전달한다. 결과의 `context`, `context_ids`, 순위가 포함된 `traces`를 기록한다. 각 Chunk의 `policy`는 프로젝트 규칙(`project_inrc2`), 원본 명세(`inrc2_original`), 선택 참고(`modeling_reference`)로 표기된다.
3. 구조화된 요청을 `normalize_requests`에 전달한다. 회차 전체에 하나의 날짜를 넣기보다 개별 발화의 `received_on`과 `speaker`를 유지한다. 내용과 ID를 보존하면서 복합 발화를 여러 레코드로 만들 때는 안정적이고 고유한 ID 부여 규칙이 필요하다. 전체 결과가 `ok`일 때 접수 순서대로 `resolve_requests`를 호출한다.
4. 현재 제약을 구성하고 후보표를 얻으면 전체 표를 `validate_roster`에 전달한다. 재편성은 `previous_roster`와 `as_of`를 쌍으로 전달한다. 해석과 검증의 독립성을 위해 벤치에서는 기대 해석으로도 별도 검증할 수 있다.

```python
from rag import build_modeling_context

evidence = build_modeling_context(
    ["오늘 밤 근무만 불가", "야간에 필요한 담당 자격 인원을 한 명 증원"],
    mode="rerostering",
    method="sparse",
    top_k=10,
)
prompt_context = evidence["context"]
```

`top_k`는 질의별 한도다. 최종 Context는 모드에 맞는 Core와 전체 질의 후보의 고유 ID 합집합이다. 자동 분해·근거 충분성 판정·Solver 호출은 포함하지 않는다. `status=candidates`인 경우에도 실제 적용 범위와 자료를 확인한다. Core가 출력되어도 근거 부족 상태를 가리는 용도로 사용하지 않는다. `category="request_interpretation"`은 `retrieve_knowledge`의 선택 필터다.

| 요청 종류 | 공통 `request_id`, `kind` 외 필드 | 처리 |
|---|---|---|
| `planning_instruction` | `policy_refs` | 기존 인스턴스 규칙만 참조 |
| `preference` | `dates`, `shifts`, `nurse_id` 또는 확인된 발화자, `strength="soft"` | 희망 휴무나 회피할 근무조 |
| `unavailability` | 동일 필드, `strength="hard"` | 승인된 영향일과 근무조 |
| `coverage_change` | `dates`, `shifts`, 원본 `skill`, 0이 아닌 정수 `delta` | 활성 변화량은 hard 최소 인원에 합산 |
| `replace` | `target_request_id`, 개인 `replacement` | 같은 간호사의 활성 개인 요청만 대체하고 새 ID 사용 |
| `cancel` | `target_request_id` | 활성 개인 요청만 취소 |

상대 날짜는 `received_on` 기준이며 `as_of`는 후순위다. `D`, `E`, `주간` 등 모호한 조와 누락된 자격은 확인한다. 종일 비가용 요청은 실제 근무조 전체를 열거한다. 단일 근무조만 비가용이면 해당 조만 포함한다. 근무표 반환은 간호사·날짜당 한 행이며 OFF 행의 `skill`은 `null`이다.

| 시나리오 | 공개된 관찰에서 확인할 것 | 관련 Chunk |
|---|---|---|
| `single_sick` | 근무 불가 대상·영향일, 해당 배정과 역할의 최소 수요 | NRRP-01, NRRP-07 |
| `advance_notice` | 공개일과 영향 시작일, 고정 접두부 | NRRP-09, NRRP-02 |
| `compound_disruption` | 분리된 요청을 같은 근무표에 함께 적용 | REQ-06, NRRP-10, NRRP-04 |
| `infeasible_shortage` | 공개된 조건으로 남은 유자격자와 필수 수요 비교 | NRRP-11, NRRP-06 |

시나리오 이름은 설명을 위한 연결점이다. 각 실행의 간호사·날짜·대상 자격·수요 등은 관찰에서 읽는다. 실패 시 마지막 채택표는 기록으로 두고 새 사건 아래에서 검증 여부를 표시한다. 시간 제한에서 후보를 찾지 못한 경우와 모델의 불가능성이 증명된 경우를 구분한다.

## 최신 벤치마크 계약

[`bench/README_forjiho.md`](../bench/README_forjiho.md)의 `StageResult`를 따른다. 반환 상태는 `ok`, `optimal`, `feasible`, `infeasible`, `timeout`, `error` 중 하나다. 성공 시 전체 근무표를, 실행 불가 또는 오류 시 `roster=None`과 이유를 반환한다. 시간 제한 status와 유효 incumbent의 존재 여부는 분리해 판단한다. 해석 결과는 `parsed_requests`로 전달하고 `tool_calls`, `retry_count`, `elapsed_sec`를 기록할 수 있다. `bench/run_bench.py`의 Agent 호출 훅은 아직 구현 대기 상태다.

벤치의 Gurobi Oracle은 수요 변화량을 minimum과 `max(0,target+delta)`에 적용한다. `perturbation_weight>0`인 재편성에서는 이전 (shift,skill) 상태와 비교하는 변경 칸 비용도 지원한다. Oracle에서 S2는 전체 연속근무 상한, S3는 연속휴무 상한만 비용에 포함한다. 동일 조 연속근무, 연속구간 하한, 휴무 H0 초기 구간을 모두 반영하는 원본 명세의 전체 목적함수와는 범위가 다르다. RAG의 원본 S2/S3 근거는 원본 명세 기준으로 읽는다.

팀 Agent의 실제 최적화 백엔드, 마지막 열린 구간의 채점 일치, 공정성·IIS·국소 수선 호출, 자동 질의 분해와 검증은 구현 후 확인이 필요하다.
