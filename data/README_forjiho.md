# 에이전트 데이터 연동

에이전트는 **기본 인스턴스로 최초 28일 근무표를 생성하고, 사건 공개일에 과거 배정을 고정한 채 남은 기간을 재편성**합니다. 저장소 루트에서 실행하며 Python 3.9 이상, 표준 라이브러리만으로 데이터를 사용할 수 있습니다.

## 0. 정답지 접근 제한 — 개발 담당자와 에이전트 모두 적용

**에이전트 구현·프롬프트 작성·모델 구성·튜닝에 평가용 정답지를 참고하거나 복사하지 마세요.** 실행 시 정답을 전달하지 않는 것뿐 아니라, 답지의 인스턴스별 값이나 정답 생성 로직을 읽고 구현에 옮기는 것도 금지합니다. 아래 경로는 접근 제한 대상을 알리기 위한 목록이며 개발 참고자료가 아닙니다.

- `data/evaluation/` 전체: 기존 요청 해석 정답, `modeling/`의 공통 수식·구성요소·목록, `gold/`의 인스턴스별 모델 명세와 연결표·검증 기록.
- `data/modeling.py`: 독립 정답 모델 생성·전개·평가 코드. 에이전트에서 import하거나 답지 대신 호출하지 않습니다.
- `data/tests/test_modeling.py`: 정답 수식과 기대값을 검증하는 평가용 테스트.
- `load_expectations()`: 구조화 해석 정답을 반환하므로 에이전트의 해석·모델 구성 입력으로 사용하지 않습니다.

정답지와 위 코드·테스트를 RAG 인덱스, 프롬프트 예시, 학습·튜닝 자료, 도구 응답, 이전 대화나 캐시에 넣지 마세요. 저장소 전체를 자동으로 검색·수집하는 경우에도 제외해야 합니다. 정답을 입력받는 Oracle과 실제 평가 대상 에이전트는 구분합니다.

에이전트는 `get_observation()`이 반환한 입력의 기본 병동 조건과 현재까지 공개된 요청 원문에서 스스로 해석하고 모델을 구성합니다. `normalize_requests()`, `resolve_requests()`, `validate_roster()`는 에이전트가 만든 해석·근무표에 사용할 수 있습니다. 정답 검사는 실험 담당자가 별도로 수행합니다.

`data/combinations.csv`, `data/combinations.json`, 생성된 시나리오 전체에는 미래 사건이 있으므로 실행자만 보관하고 에이전트에 전달하지 않습니다. `get_observation()`은 정답지·미래 사건과 원본 요청의 파싱 주석을 제거하지만, 파일 접근 권한 자체를 차단하는 보안 장치는 아닙니다.

## 1. 연결할 데이터와 함수

| 함수 | 용도 |
|---|---|
| `load_instance(instance_id)` | 기본 병동 조건 확인 |
| `generate_scenario(instance_id, scenario_id, seed)` | 병동·공통 시나리오·시드로 사건 구체화 |
| `get_observation(scenario, as_of, current_roster=None)` | 에이전트에게 전달할 시점별 입력 |
| `normalize_requests(parsed_requests, context)` | 해석한 요청의 날짜·ID·근무조 정규화 |
| `resolve_requests(requests)` | 접수 순서대로 변경·취소 반영 |
| `validate_roster(...)` | 생성한 표의 hard 조건 검사 |

기본 인스턴스는 `inrc2_30n_28d`, `inrc2_40n_28d`, `inrc2_50n_28d`입니다. 공통 시나리오는 `single_sick`, `advance_notice`, `compound_disruption`, `infeasible_shortage`이며 모든 인스턴스에 적용됩니다.

`scenarios/` 파일은 공통 정의입니다. 에이전트에 전달하기 전에 `generate_scenario()`로 날짜·대상이 있는 구체적인 사건을 만듭니다. 생성된 사건 전체에는 미래 정보가 있으므로 실행 코드만 보관하고, **에이전트에는 `get_observation()` 결과를 전달**합니다.

## 2. 최초 편성과 사건 공개

```python
from data import generate_scenario, get_observation

scenario = generate_scenario("inrc2_30n_28d", "single_sick", seed=42)
initial_input = get_observation(scenario, "2027-02-01")
# current_roster = my_agent(initial_input)

# 최초 표가 생성된 뒤 사건 공개일로 진행합니다.
event_date = scenario["events"][0]["announced_on"]
# event_input = get_observation(scenario, event_date, current_roster)
# revised_roster = my_agent(event_input)
```

`my_agent`는 연동 위치를 나타내는 예시 이름이며 데이터 패키지가 제공하는 함수가 아닙니다. 에이전트의 실제 실행 함수와 반환 형식은 구현에서 정합니다. 복합 사건도 같은 날 공개되므로 같은 날짜에 한 번 재편성합니다.

| 관찰 필드 | 의미 |
|---|---|
| `instance` | 간호사·자격·계약·근무조·수요·규칙·초기 이력 |
| `as_of` | 현재 날짜 |
| `requests` | 월초 요청 + 현재까지 공개된 모든 사건 원문 |
| `new_events` | 현재 날짜에 새로 공개된 사건 |
| `current_roster` | 현재 채택된 표 |
| `fixed_assignments` | 전날까지의 변경 불가 배정 |
| `modifiable_dates` | 현재 날짜부터 28일까지 |

`advance_notice`는 공개 하루 뒤부터 3일간 경조사 휴가가 적용됩니다. 공개일과 영향일은 다릅니다. 10일에 11~13일 휴가를 알게 되면 9일까지 고정하고 10~28일을 재편성합니다. 실행 코드가 날짜와 채택한 표를 관리하며 데이터 함수는 상태를 저장하지 않습니다.

## 3. 모델링할 때 읽을 기본 조건

- `nurses`: 원본 `nurse_id`, 보유 `skills`, 적용 `contract_id`.
- `coverage`: 날짜·근무조·담당 자격별 `minimum`과 `target`. 최소 미달은 hard 위반, 목표 미달은 soft 비용. 목표는 상한이 아닙니다.
- `rules`: 하루 한 근무·자격별 최소 인원·금지 전환·필수 자격의 hard 조건.
- `contracts`, `shift_types`: 총 배정·연속근무·휴무·주말 등의 soft 기준.
- `history`: 시작 직전 근무와 연속일수·누적 카운터. 첫날에도 반영합니다.
- `source_objective`: 원본 S1~S7 가중치. 실제 비용 계산이나 최적화 구현은 포함하지 않습니다.

근무조는 `Early`, `Day`, `Late`, `Night`의 4개이며 `OFF`는 비근무입니다. `Early`와 `Day`를 합치지 않습니다. 자격은 `HeadNurse`, `Nurse`, `Caretaker`, `Trainee`이고 한 사람이 한 근무에서 충족할 자격 수요는 하나입니다.

## 4. 자연어 해석과 정규화

권장 흐름은 **자연어 해석 → 정규화 → 모델 구성 → 솔버 → 검증·수정**입니다. `normalize_requests()`는 문장 파서나 LLM이 아니라 이미 구조화한 해석을 검사하는 함수입니다.

```python
from data import load_instance, normalize_requests, resolve_requests

instance = load_instance("inrc2_30n_28d")
parsed = [{"request_id": "new", "kind": "unavailability", "nurse_id": "NU_8",
           "dates": [10], "shifts": ["Early", "Day", "Late", "Night"],
           "strength": "hard"}]
result = normalize_requests(parsed, {"instance": instance, "received_on": "2027-02-10"})
assert result["status"] == "ok"
active_requests = resolve_requests(result["requests"])
```

원문에 적힌 `request_id`를 그대로 사용합니다. 위 예시는 정규화 호출 방법만 보여줍니다. 실제 사건의 간호사와 날짜는 해당 원문에서 해석해야 합니다.

원본 희망 휴무는 `preference`/`soft`, 승인 병가·휴가는 `unavailability`/`hard`입니다. 수요 증가는 `coverage_change`이며 날짜·근무조 외에 `skill`, `delta`가 필요합니다. 종류별 필드는 [전체 README](README.md#데이터-출처와-구성-상세)를 참고하세요.

실제 실행에서는 `requests` 전체를 다시 해석하거나 기존 해석에 새 사건을 누적합니다. 같은 요청을 두 번 누적하면 ID 중복 오류가 납니다. `status`가 `ok`가 아니면 부분 결과만 적용하지 말고 오류·누락을 처리합니다. `오늘`·`내일`은 해당 메시지의 `received_on`을 기준으로 정규화합니다.

## 5. 근무표 반환과 검증

전체 간호사 × 28일의 리스트로 반환합니다. 근무 행에는 담당 자격을 하나 지정하고, 비근무는 `OFF`와 `null`입니다.

```json
[
  {"nurse_id": "HN_0", "date": "2027-02-10", "shift": "Night", "skill": "HeadNurse"},
  {"nurse_id": "HN_1", "date": "2027-02-10", "shift": "OFF", "skill": null}
]
```

위 JSON은 두 행의 형식 예시이며 완전한 근무표가 아닙니다. 최초 표도 수정표도 전체 기간을 포함해야 합니다.

```python
from data import validate_roster

# 최초 편성:
# report = validate_roster(current_roster, initial_input["instance"], requests=active_requests)

# 재편성:
# report = validate_roster(
#     revised_roster, event_input["instance"],
#     previous_roster=current_roster, as_of=event_date,
#     requests=active_requests,
# )
# if report["valid"]:
#     current_roster = revised_roster
# else:
#     실패 상태를 기록하고 기존 current_roster 유지
```

과거는 근무조와 담당 자격 모두 고정합니다. `validate_roster()`는 hard 검증이며 soft 목적값·최적성은 계산하지 않습니다. 자연어 요청을 해석한 구조화 조건을 전달해야 사건 준수도 검사할 수 있습니다.

`infeasible_shortage`는 실패 대응을 확인하는 사례입니다. 해 없음·시간 초과·입력 해석 오류를 구분해 반환하고, 실패한 수정표를 채택하지 않습니다. 최초 편성이 실패하면 현재 표가 없으므로 일반 재편성 흐름을 진행하지 말고 그 실패를 기록합니다.

**`evaluation/` 및 `load_expectations()`는 실험 평가용입니다. 에이전트의 해석·최적화 입력으로 사용하지 않습니다.**

## 6. 입력 미리보기

```bash
python3 -m data.example --instance inrc2_30n_28d --scenario single_sick --seed 42
python3 -m data.preview --seeds 42
```

첫 명령은 월초 입력 요약, 두 번째는 실행자 관점의 전체 12개 조합과 미래 사건 요약입니다. 실제 표를 만들거나 에이전트를 실행하지 않습니다. 전체 조합 확인 방법은 [실험 문서](README_forsoochan.md#전체-조합-확인)를 참고하세요.
