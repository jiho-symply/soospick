# 데이터 구성과 실험 활용

실험 단위는 **기본 인스턴스 × 공통 시나리오 × 난수 시드**입니다. 데이터는 문제 조건과 자연어 사건·기대 해석·모델링 답지를 제공하며 근무표·최적 목적값·실험 결과는 아직 제공하지 않습니다.

## 0. 실험 담당자가 사용할 정답지와 파일 위치

아래 경로는 `soospick/` 기준입니다. 평가 담당자만 정답지와 정답 생성 코드를 사용합니다. 에이전트 개발·프롬프트·RAG·학습·튜닝·도구 응답에 섞지 마세요. 에이전트에는 `get_observation()`의 반환값만 전달합니다.

| 위치 | 내용과 용도 |
|---|---|
| `data/instances/*.json` | 기본 병동 입력 3개. 에이전트 입력을 만들 때도 원본 파싱 주석은 `get_observation()`으로 제거 |
| `data/scenarios/*.json` | 공통 사건 정의 4종. 실제 날짜·대상은 인스턴스와 시드로 생성 |
| `data/combinations.csv`, `data/combinations.json` | 시드 0·1·42의 36개 사례 미리보기. 미래 사건 포함, 실행자 전용 |
| `data/evaluation/<instance_id>.json` | 기존 월초 요청의 구조화 해석 정답 |
| `load_expectations(scenario)` | 생성된 시나리오의 사건별 구조화 해석 정답. 정답 근무표는 아님 |
| [FORMULATION.md](evaluation/modeling/FORMULATION.md) | 공통 변수·제약식·목적함수와 이력·기간 끝의 평가 정책 |
| [components.json](evaluation/modeling/components.json) | 요구사항 종류를 수식·목적항·전처리에 연결하는 공통 구성요소 목록 |
| [catalog.json](evaluation/modeling/catalog.json) | 세 기본 인스턴스의 모델링 답지 경로 목록 |
| `data/evaluation/gold/<instance_id>/MODEL.md` | 사람이 읽는 인스턴스별 연결표, 가중치, 실제 수식 적용 예 |
| 같은 폴더의 `model.json` | 전체 실제 파라미터·변수 정의·선택 구성요소·요청별 연결과 모델링 동작 |
| 같은 폴더의 `manifest.json` | 수식 버전·입력/모델 해시·전개 크기·검증과 풀이 상태 |
| `data/modeling.py` | 에이전트와 독립적인 정답 명세 생성·선형식 전개·근무표 검증. 솔버 실행 기능은 없음 |
| `data/tests/test_modeling.py` | 작은 일정 전수 열거, 이력·벌점·요청 변경·과거 고정 등 정답 수식 검증 |

현재 저장된 모델링 답지는 **월초 기본 인스턴스 3개**입니다. 시나리오별 재편성 답지나 최적 스케줄을 미리 저장해둔 것은 아닙니다. `manifest.json`에는 `solution.status="not_computed"`이고 목적값·하한·gap·스케줄 경로는 null입니다. `validation.human_review="not_recorded"`, `solver_run="not_performed"`도 구분해 읽으세요. 모델링 테스트 통과가 최적성 증명은 아닙니다.

### 정답 모델을 이용한 평가

```python
from data.modeling import build_modeling_answer, compile_model, evaluate_modeling_answer

answer = build_modeling_answer('inrc2_30n_28d')
explicit_model = compile_model(answer)
# report = evaluate_modeling_answer(answer, agent_roster)
```

`explicit_model`에는 정수변수의 상하한, 선형 제약의 계수·부등호·우변·구성요소, 목적함수 계수가 있습니다. 벌점변수도 이미 포함되어 있으므로 솔버 연결 시 soft slack을 다시 추가하면 안 됩니다. `evaluate_modeling_answer()`는 에이전트의 근무표를 독립 정답 수식으로 검사하고 비용을 재계산합니다. 반환값의 `valid=true`는 hard 조건 준수를 뜻하며 최적해라는 뜻은 아닙니다. 잘못된 근무표 구조는 `ValueError`로 반환되므로 평가 실패로 기록합니다.

재편성 정답은 같은 API에 `additional_requests`, `previous_roster`, `as_of`를 전달해 구성합니다. **`additional_requests`에는 현재까지 공개된 사건의 정답 해석만 넣습니다. 월초 요청은 자동으로 포함되므로 다시 넣지 않습니다.** 변경·취소가 있으면 공개 순서대로 전달합니다. 재편성 결과는 함수가 반환하며 자동 저장하지 않습니다.

재편성 최적성 격차는 같은 기준 근무표·공개일·사건·목적함수에서 구한 최적해와 비교해야 합니다. 각 방법이 자기 기준표를 쓰는 전체 운영 실험은 가능하지만, 서로 다른 기준표의 결과를 같은 최적화 문제의 optimality gap으로 비교하지 마세요. 현재 기본 목적함수는 S1~S7 가중합이고, 재편성은 변경 칸당 5를 더합니다. 근무조 또는 담당 자격이 바뀌면 1칸 변경입니다.

모델링 답지를 비교할 때 변수 이름·행 수·코드 문자열이 같아야 정답인 것으로 채점하지 마세요. 같은 의미의 다른 수식 표현이 가능하므로 요구사항·파라미터·hard/soft·목적함수와 수학적 동작을 비교합니다. 최적해도 여러 개일 수 있으므로 최종 근무표의 완전 일치를 요구하지 않습니다.

### 재생성 및 실험 전 확인

```bash
python -m data.generate --check
python -m data.modeling --check
python -m unittest discover -s data/tests -v
```

인스턴스의 수치나 요청 조건을 바꿨다면 `python -m data.modeling`으로 모델링 답지를 다시 생성합니다. 원문 말투만 바뀌면 같은 수리문제를 유지하고, 실제 수치·활성 요청·기준표·수식 버전이 바뀌면 정답 식별자가 달라집니다. 실험 기록에는 시나리오 `case_id`와 모델링 답지 `case_id`를 별도 필드로 저장하고 수식 버전·해시도 남깁니다. 독립 정답 생성기는 에이전트 구현과 별도로 검토해야 하며, 같은 솔버의 같은 결과만으로 모델링의 정확성을 확정하지 않습니다.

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
