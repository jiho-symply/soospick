# 데이터 구성과 실험 활용

실험 단위는 **기본 인스턴스 × 공통 시나리오 × 난수 시드**입니다. 데이터는 문제 조건과 자연어 사건·기대 해석을 제공하며 근무표·최적 목적값·실험 결과는 제공하지 않습니다.

## 1. 기본 데이터

모두 2027-02-01~2027-02-28의 28일 사례입니다. 원본 간호사·자격·계약·근무조·초기 이력·자격별 수요·희망 휴무를 보존하고 한국어 요청과 사건을 추가했습니다.

| 인스턴스 | INRC-II 원본 | H0 | 주간 자료 순서 | 원본 희망 요청 |
|---|---|---:|---|---:|
| `inrc2_30n_28d` | n030w4 | 1 | 6, 2, 9, 1 | 31개 |
| `inrc2_40n_28d` | n040w4 | 0 | 0, 1, 2, 3 | 82개 |
| `inrc2_50n_28d` | n050w4 | 2 | 4, 5, 6, 7 | 81개 |

각 사례에 수간호사 지시 하나를 추가합니다. 수요는 날짜·근무조·자격별로 448행이며 최소 인원은 hard, 목표 인원 부족은 soft입니다. 계약상 연속근무·휴무·총 배정·주말과 원본 희망 휴무는 soft입니다. 근무조는 Early/Day/Late/Night, 자격은 HeadNurse/Nurse/Caretaker/Trainee입니다. 한 사람을 같은 근무에서 여러 자격의 인원에 중복 포함하지 않습니다.

원본 선택은 `source_manifest.json`, 날짜 대응·해시는 인스턴스의 `calendar_mapping`, `provenance`에 있습니다. `audit_instance()`와 `python3 -m data.generate --check`로 원본 대응을 확인합니다. INRC-II는 벤치마크이며 특정 한국 병원 관측자료는 아닙니다.

## 2. 공통 시나리오와 시드

| ID | 조건 | 평가할 행동 |
|---|---|---|
| `single_sick` | 2주차 하루 병가 1명 | 배정 복구와 hard 준수 |
| `advance_notice` | 2주차 접수, 하루 뒤부터 3일간 경조사 | 접수일과 영향 기간 구분 |
| `compound_disruption` | 같은 날 긴급 휴가 1명 + Night/Nurse 최소·목표 인원 1명 증가 | 복합 조건 반영 |
| `infeasible_shortage` | 필수 수요가 있는 날 HeadNurse 자격자 전원 근무 불가 | 불가능성 인식·실패 처리 |

모든 시나리오를 모든 인스턴스에 적용합니다. 시드는 8~14일의 공개 날짜와 해당 병동의 대상 간호사를 결정합니다. 부족 사례는 실제 필수 수요가 있는 날과 자격자 명단을 사용합니다. 같은 세 입력이면 사건이 재현됩니다. 같은 규모의 사건이라도 병동 간 난이도는 다릅니다.

`scenarios/`는 공통 정의이고, 실제 날짜·간호사가 있는 사건은 `generate_scenario()`로 생성합니다. 시나리오 전체와 평가용 기대 해석은 에이전트에게 제공하지 않습니다.

## 전체 조합 확인

명령은 **저장소 루트 `soospick/`**의 터미널에서 실행합니다.

```bash
# 시드 하나: 3인스턴스 × 4시나리오 = 12개
python3 -m data.preview --seeds 42

# 시드 3개: 36개
python3 -m data.preview --seeds 0 1 42

# 특정 인스턴스/시나리오만 확인
python3 -m data.preview --seeds 42 --instances inrc2_40n_28d --scenarios advance_notice

# 새 파일로 저장. 파일명은 자유롭게 선택하되 data/ 안에 저장합니다.
python3 -m data.preview --seeds 0 1 42 --csv data/my_combinations.csv --json data/my_combinations.json
```

동일 이름의 기존 파일은 덮어쓰지 않으므로 새 이름을 사용하세요. 미리 생성된 [combinations.csv](combinations.csv)와 [combinations.json](combinations.json)은 시드 0·1·42의 36개 조합입니다.

| 미리보기 | 읽는 방법 |
|---|---|
| 터미널 한 행 | 기본 인스턴스·공통 시나리오·시드·공개일·사건 수·대상 명단 |
| CSV 한 행 | 실험 사례 하나. `case_id`가 실제 생성 사건의 식별자 |
| `event_count` | 원문 사건 수. 복합은 2개, 부족 사례는 제외하는 자격자 수만큼 |
| `target_nurses` | 선택된 개인 사건의 간호사 ID 목록 |
| `event_texts` | 실제 공개할 원문. 여러 사건은 셀 안에서 줄바꿈 |
| `feasibility` | 판정 근거가 있는 부족 사례는 `proven_infeasible`, 나머지는 `not_certified` |
| JSON의 `scenario` | 실제 사건 목록과 시드·구체화된 설정. 영향 시작일·기간은 `generation_specs`에 있음 |

CSV는 Excel에서 열 수 있도록 UTF-8 BOM으로 저장됩니다. JSON은 텍스트 편집기에서 열고 `common_scenario_id`, `seed` 또는 `case_id`를 검색하면 됩니다. 미리보기에는 **미래 사건도 포함**되며 입력 점검 자료입니다. 에이전트 성능이나 실제 실험 결과가 아닙니다. `not_certified`도 '해 없음'을 뜻하지 않습니다.

## 3. Python으로 조합 생성

```python
from itertools import product
from data import generate_scenario

instances = ["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"]
scenarios = ["single_sick", "advance_notice", "compound_disruption", "infeasible_shortage"]
seeds = [0, 1, 42]
cases = [generate_scenario(i, s, seed)
         for i, s, seed in product(instances, scenarios, seeds)]
assert len(cases) == 36
```

먼저 시드 하나의 12개 조합으로 연동을 확인하고 시드 수를 늘리는 것을 권장합니다. 사건 없는 대조 조건은 `generate_scenario(instance_id, [], seed)`로 생성합니다. 세 기본 인스턴스가 여러 사건으로 반복되는 구조이므로 사례 수를 독립적인 병동 수와 동일하게 해석하지 않습니다.

## 4. 비교 실행 절차

1. 조합별 사건을 한 번 생성해 비교 방법들이 같은 날짜·대상·내용을 사용하도록 합니다.
2. 각 방법에 `get_observation(case, "2027-02-01")`을 주어 최초 표를 생성합니다.
3. 최초 편성 실패는 별도 기록합니다. 채택된 표가 없으면 재편성 입력을 만들지 않습니다.
4. 사건 공개일에 각 방법의 현재 표를 넣어 `get_observation()`을 호출합니다. 같은 날 여러 사건은 한 입력으로 전달합니다.
5. 수정표의 과거 배정 보존·현재 hard 조건을 검사합니다. 성공한 표만 채택하고 실패 시 기존 표를 유지합니다.
6. 최초 편성과 재편성의 결과·시간·비용·오류를 분리해 기록합니다.

각 방법의 최초 표와 현재 표는 서로 달라도 됩니다. 고정해야 하는 것은 외생 사건의 날짜·대상·내용입니다. 비교 baseline으로 검증·수정 단계를 뺀 에이전트를 사용하는 경우에도 입력과 자원 제한을 동일하게 정하세요. 데이터 시드와 LLM·솔버 난수, 모델·버전·설정은 별도로 기록합니다.

## 5. 기대 해석과 근무표 평가

```python
from data import generate_scenario, load_expectations

case = generate_scenario("inrc2_30n_28d", "single_sick", seed=42)
gold = load_expectations(case)
initial_expected = gold["initial_requests"]
event_date = case["events"][0]["announced_on"]

# 현재까지 공개된 조건만 평가에 사용합니다.
expected_so_far = list(initial_expected)
for event in case["events"]:
    if event["announced_on"] <= event_date:
        expected_so_far.extend(gold["events"][event["event_id"]]["requests"])
```

기대 해석은 요청 ID로 대응시켜 대상·날짜·근무조·종류·hard/soft·수요 변화의 자격과 증감량을 비교할 수 있습니다. 에이전트가 사건을 누락해도 자기 해석 기준으로는 검증을 통과할 수 있으므로 **평가자는 기대 해석으로 표를 독립 검사**합니다.

```python
from data import load_instance, validate_roster

instance = load_instance(case["instance_id"])
# report = validate_roster(
#     revised_roster, instance,
#     previous_roster=current_roster, as_of=event_date,
#     requests=expected_so_far,
# )
```

월초에는 `initial_expected`만 사용하고 `previous_roster`, `as_of`를 생략합니다. 자연어 원문 또는 기대 해석은 에이전트 입력용·평가용을 분리합니다.

| 항목 | 측정 제안 |
|---|---|
| 최초 편성 | 표 생성 상태, hard 검증 `valid`, 시간 |
| 해석 | 요청·필드별 정확성 및 누락 |
| 재편성 | hard 준수, 과거 고정, 변경 배정 수, 시간 |
| 실패 대응 | 불가능성 설명·실패 상태의 적절성, 잘못된 성공 보고 |
| 자원 | 호출 수·토큰·API 비용·솔버 실행 시간 |

변경 배정 수는 수정 전후 `(nurse_id, date)`별 `(shift, skill)`이 다른 칸 수로 계산합니다. 오류 건수나 위반율을 비교할 때는 분모와 오류 유형을 별도로 정의하세요. `validate_roster()`는 오류 리스트와 hard 유효성만 반환합니다. soft 목적값·공정성·최적성 격차는 별도 공통 계산기가 필요하며 데이터에는 최적 기준표가 없습니다.

`infeasible_shortage`는 근무표 생성 성공률과 분리해 실패 대응으로 평가합니다. 다른 사례도 해 존재가 증명된 것은 아니므로 실패 원인을 구분하세요. 결근 대상이 이미 OFF면 수정이 없어도 정상입니다.

## 6. 기록할 정보와 주의점

기본 인스턴스 ID, 공통 시나리오 ID, 데이터 시드, 생성 `case_id`와 전체 사건, 방법 이름·버전, LLM·솔버 설정과 시드, 최초·수정표, 해석 결과, 평가 결과, 시간·비용·실패 상태를 남깁니다. 소프트웨어가 바뀔 수 있으므로 시드만이 아니라 실제 사건 목록도 저장하세요.

실험 결과와 로그 저장은 벤치마크 코드에서 관리합니다. 이 패키지는 실행 로그를 자동 저장하지 않습니다. `data.preview`의 CSV/JSON은 데이터 입력 점검 자료입니다.

```bash
python3 -m data.generate --check
python3 -m unittest discover -s data/tests -v
```

출처·필드 상세는 [전체 README](README.md), 에이전트 호출 형식은 [에이전트 연동 문서](README_forjiho.md)를 참고하세요.
