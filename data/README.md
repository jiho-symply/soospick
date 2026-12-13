# data/ — INRC-II 기반 28일 간호사 편성·재편성 인스턴스

이 데이터는 **월초 근무표 편성 후, 돌발 사건이 공개되면 남은 기간을 재편성하는 실험**에 사용합니다. 간호사 30명·40명·50명의 기본 인스턴스와 모든 인스턴스에 적용하는 공통 시나리오 4종을 제공합니다.

- [인스턴스 구성과 사용](#인스턴스-구성과-사용): 실제 문제의 입력, 데이터 해석, 시점별 실행 흐름
- [데이터 출처와 구성 상세](#데이터-출처와-구성-상세): INRC-II 원본 선택, 생성 방법, 전체 필드·API·검증
- [에이전트 연동](README_forjiho.md): 에이전트에 전달할 입력과 근무표 반환·검증
- [실험 활용](README_forsoochan.md): 조합 생성·공정한 비교 실행·평가와 기록
- [전체 조합 CSV](combinations.csv) / [전체 조합 JSON](combinations.json): 시드 0·1·42의 36개 사례 미리보기
- [모델링 답지](evaluation/modeling/FORMULATION.md): 요구사항별 수식·목적함수와 [인스턴스별 답지 목록](evaluation/modeling/catalog.json). 최적 스케줄은 아직 미계산

## 모델링 정답 확인

`evaluation/<instance_id>.json`은 기존 자연어 **해석 정답**이고, `evaluation/modeling/`과 `evaluation/gold/<instance_id>/`는 **수리모델 정답**입니다. 모델링 답지는 공통 구성요소의 변수·제약식·목적함수와 각 인스턴스의 실제 날짜·사람·수요·계약·이력을 연결합니다.

| 인스턴스 | 사람이 읽는 답지 | 전체 파라미터·요청 연결 |
|---|---|---|
| 30명 | [MODEL.md](evaluation/gold/inrc2_30n_28d/MODEL.md) | [model.json](evaluation/gold/inrc2_30n_28d/model.json) |
| 40명 | [MODEL.md](evaluation/gold/inrc2_40n_28d/MODEL.md) | [model.json](evaluation/gold/inrc2_40n_28d/model.json) |
| 50명 | [MODEL.md](evaluation/gold/inrc2_50n_28d/MODEL.md) | [model.json](evaluation/gold/inrc2_50n_28d/model.json) |

각 폴더의 `manifest.json`에는 모델 해시·전개 크기·검증과 풀이 상태가 있습니다. **이번 답지는 솔버를 실행하지 않았으며, `schedule.json`이나 최적 목적값은 제공하지 않습니다.** `get_observation()`은 이 평가 전용 답지를 에이전트에 전달하지 않습니다.

```bash
# soospick/에서 실행. 기존 인스턴스와 해석 정답을 먼저 생성한 뒤 사용
python -m data.modeling
python -m data.modeling --check
```

새 등록 인스턴스도 같은 명령으로 답지를 생성할 수 있습니다. 자연어 말투만 달라지면 같은 수리문제를 유지하며, 수치·활성 요청·기준표·수식 버전이 바뀌면 다른 정답 식별자가 됩니다. 세부 수식과 Python API는 [모델링 문서](evaluation/modeling/FORMULATION.md)에 있습니다.

## 인스턴스 구성과 사용

### 실험 사례의 단위

```text
실험 사례 = 기본 인스턴스 × 공통 시나리오 × 난수 시드
```

| 구성 | 정의하는 내용 | 용도 |
|---|---|---|
| 기본 인스턴스 | 사람·기간·근무조·자격별 수요·규칙·계약·이력·월초 요청 | 최초 근무표 편성 |
| 공통 시나리오 | 발생할 사건의 종류와 규모 | 사건 조건 선택 |
| 난수 시드 | 사건 공개 날짜와 대상 선택 | 재현 가능한 실험 생성 |
| 기대 해석 | 자연어에서 추출해야 할 대상·날짜·조건 | 해석 평가. 에이전트 입력에서 제외 |

예를 들어 `inrc2_30n_28d × single_sick × 42`는 30명 병동에서 시드 42로 선택한 2주차 날짜와 간호사에게 하루 병가가 발생하는 사례입니다. 동일한 시나리오를 40명·50명 병동에도 그대로 적용합니다. 대상은 각각의 실제 명단에서 선택하므로 간호사 ID를 맞추는 작업은 필요하지 않습니다.

기본 인스턴스 3개 × 공통 시나리오 4개이므로 **시드 하나당 12개 사례**를 구성할 수 있습니다. 시드는 임의의 정수이며 같은 세 입력을 사용하면 같은 사건이 재현됩니다. 같은 사건 규모라도 병동의 수요·자격 구조에 따라 재편성 난이도는 달라집니다.

### 기본 인스턴스를 읽는 순서

모든 사례는 **2027-02-01~2027-02-28**의 독립 병동 문제입니다. `instances/`의 ID는 `inrc2_30n_28d`, `inrc2_40n_28d`, `inrc2_50n_28d`입니다.

| 순서 | 필드 | 해석 |
|---:|---|---|
| 1 | `nurses` | 누가 근무하는가? 각 사람의 `nurse_id`, 보유 `skills`, 적용 `contract_id` |
| 2 | `shifts` | 어떤 근무를 배정하는가? `Early`, `Day`, `Late`, `Night`, 비근무 `OFF` |
| 3 | `coverage` | 언제 어떤 근무·자격에 몇 명이 필요한가? |
| 4 | `rules` | 반드시 지켜야 하는 조건은 무엇인가? |
| 5 | `contracts`, `shift_types` | 근무일수·연속근무·휴무·주말에 어떤 soft 기준이 있는가? |
| 6 | `history` | 시작 직전 어떤 근무를 했고 몇 일째 이어지고 있는가? |
| 7 | `initial_requests` | 월초에 이미 접수한 수간호사·간호사의 자연어 요청은 무엇인가? |

`provenance`, `calendar_mapping`은 수치의 출처를 확인할 때 읽습니다. `source_objective`는 원본 비용 정의이며 계산된 목적값이 아닙니다.

수요 행의 예:

```json
{"date": "2027-02-03", "shift": "Early", "skill": "Nurse", "minimum": 1, "target": 2}
```

**2월 3일 Early에 Nurse 역할을 담당할 사람이 최소 1명, 목표 2명 필요하다**는 뜻입니다. 최소 인원 미달은 hard 위반, 목표 인원 미달은 soft 비용입니다. 목표 인원은 상한이 아닙니다. 각 인스턴스에는 28일 × 4근무조 × 4자격의 448행이 있습니다.

`Early`와 `Day`는 별도 근무조입니다. 자격은 `HeadNurse`, `Nurse`, `Caretaker`, `Trainee`이고, 여러 자격을 가진 사람도 같은 근무에서 **한 자격의 인원만** 충족합니다.

`history`의 `last_shift="Night"`, `consecutive_work=5`는 시작 직전 나이트였고 이미 5일 연속 일했다는 뜻입니다. 첫날 편성도 이 이력과 연결됩니다.

하루 한 근무·최소 인원·필수 자격·금지 전환은 hard입니다. 원본 계약의 연속근무·휴무·총 배정·주말 조건과 희망 휴무는 soft입니다. 예를 들어 `max_consecutive_work=5`를 초과하면 원본 비용이 발생하며 그 자체로 hard 위반은 아닙니다. 승인 병가 같은 사건은 추가 hard 조건입니다.

### 적용할 수 있는 공통 시나리오

| ID | 사건 | 모든 인스턴스에서의 대상 선택 |
|---|---|---|
| `single_sick` | 2주차 하루 병가 1명 | 전체 명단에서 1명 |
| `advance_notice` | 2주차 통보, 하루 뒤부터 3일간 경조사 | 전체 명단에서 1명 |
| `compound_disruption` | 같은 날 긴급 휴가 1명 + Night/Nurse 수요 1명 증가 | 전체 명단에서 1명, 자격별 수요에 증가분 추가 |
| `infeasible_shortage` | 필수 수요가 있는 날 HeadNurse 자격자 전원 근무 불가 | 해당 병동의 HeadNurse 자격자 전체 |

공개일은 시드로 8~14일에서 선택합니다. 자격 인력 부족은 그중 실제 필수 수요가 있는 날을 선택하며, 해 없음 대응을 확인하는 스트레스 사례입니다. 다른 사례는 해 존재를 보장하지 않습니다.

`scenarios/` 파일은 공통 정의입니다. 파일 전체를 바로 에이전트에 넘기지 않고, 인스턴스와 시드로 구체화한 뒤 해당 날짜의 관찰을 전달합니다.

### 시점별 입력과 재편성 흐름

```text
1일: 기본 조건 + 월초 요청 → 최초 근무표 생성
사건 공개일: 기본 조건 + 공개된 요청 + 현재 근무표 → 남은 기간 재편성
검증 성공: 새 근무표 채택 / 실패: 현재 근무표 유지·실패 기록
```

**공개일과 영향일은 별개**입니다. 10일에 “11~13일 경조사”를 접수했다면 9일까지의 배정은 고정하고 10~28일을 수정할 수 있습니다. 실제 휴가 기간은 11~13일입니다.

| 관찰 필드 | 에이전트에 전달하는 내용 |
|---|---|
| `instance` | 병동 기본 조건 |
| `as_of` | 현재 날짜 |
| `requests` | 월초 요청 + 현재까지 공개된 사건 원문 전체 |
| `new_events` | 현재 날짜에 새로 공개된 사건 |
| `current_roster` | 직전에 채택한 실제 근무표 |
| `fixed_assignments` | 전날까지의 변경 불가 배정 |
| `modifiable_dates` | 현재 날짜부터 28일까지 |

월초에는 근무표 없이 호출합니다. 이후에는 외부에서 생성한 표를 전달합니다. 근무표 한 행은 다음과 같으며 재편성 결과도 28일 전체를 포함합니다.

```json
{"nurse_id": "HN_0", "date": "2027-02-10", "shift": "Night", "skill": "HeadNurse"}
```

비근무는 `shift="OFF"`, `skill=null`입니다. 과거 고정은 근무조와 담당 자격 모두에 적용됩니다. 데이터 함수는 시간을 자동 진행하거나 근무표를 생성하지 않으며, 실행 코드가 현재 날짜와 채택한 표를 관리합니다.

### 최소 사용 예제

```python
from data import generate_scenario, get_observation, load_expectations

scenario = generate_scenario("inrc2_40n_28d", "single_sick", seed=42)
initial_input = get_observation(scenario, "2027-02-01")
# current_roster = my_agent(initial_input)
# event_date = scenario["events"][0]["announced_on"]
# event_input = get_observation(scenario, event_date, current_roster)
# updated_roster = my_agent(event_input)

expected = load_expectations(scenario)  # 평가용으로만 사용
```

`load_expectations()`는 월초·사건의 구조화 기대 해석을 제공합니다. 이는 자연어를 어떻게 해석해야 하는지의 정답이며 정답 근무표가 아닙니다. `normalize_requests()`는 에이전트가 해석한 구조화 결과를 정규화하고, `validate_roster()`는 외부에서 생성한 표의 hard 조건을 검사합니다.

여러 실험을 생성할 때는 다음과 같이 조합합니다.

```python
from itertools import product
from data import generate_scenario

instance_ids = ["inrc2_30n_28d", "inrc2_40n_28d", "inrc2_50n_28d"]
scenario_ids = ["single_sick", "advance_notice", "compound_disruption", "infeasible_shortage"]
cases = [generate_scenario(i, s, seed)
         for i, s, seed in product(instance_ids, scenario_ids, [0, 1, 42])]
assert len(cases) == 36
```

---

## 전체 조합 확인

저장소 루트 `soospick/`의 터미널에서 다음 명령을 실행합니다.

```bash
python3 -m data.preview --seeds 42
python3 -m data.preview --seeds 0 1 42
```

각각 12개·36개 사례의 인스턴스, 공통 시나리오, 시드, 공개 날짜, 사건 수, 대상 간호사를 출력합니다. 이미 생성된 `data/combinations.csv`는 Excel에서 열어 한 행씩 확인할 수 있습니다. JSON의 `scenario.events`에는 공개할 원문이, `generation_specs`에는 영향 시작일·기간 등이 있습니다. 미래 사건을 포함하는 입력 점검 자료이며 에이전트 성능 결과가 아닙니다.

다른 시드 조합은 새 파일명으로 저장합니다. 기존 파일은 덮어쓰지 않습니다.

```bash
python3 -m data.preview --seeds 2 3 --csv data/my_combinations.csv --json data/my_combinations.json
```

선택 필터·열 설명은 [실험 문서의 전체 조합 확인](README_forsoochan.md#전체-조합-확인)에 있습니다.

---

## 데이터 출처와 구성 상세

### 데이터 설정과 출처

INRC-II 공개 벤치마크의 30명·40명·50명 사례에서 초기 이력 하나와 주간 자료 네 개씩을 선택합니다. 인원·수요·계약의 수치 보정 없이 원본 값을 사용합니다. 특정 한국 병원에서 수집한 관측자료는 아닙니다.

모두 월요일 시작인 **2027-02-01~2027-02-28**에 대응시켰습니다. 세 파일은 다른 달이 아니라 서로 다른 규모의 독립 병동 사례입니다.

| 인스턴스 ID | 원본 데이터셋 | 간호사 | 초기 이력 | 1~4주에 사용할 WD 번호 |
|---|---|---:|---|---|
| `inrc2_30n_28d` | `n030w4` | 30명 | H0-1 | 6, 2, 9, 1 |
| `inrc2_40n_28d` | `n040w4` | 40명 | H0-0 | 0, 1, 2, 3 |
| `inrc2_50n_28d` | `n050w4` | 50명 | H0-2 | 4, 5, 6, 7 |

각 사례에는 날짜·근무조·자격 조합 448행(28일 × 4근무조 × 4자격)이 있습니다. 원본에서 옮긴 희망 요청은 각각 31개·82개·81개이고, 수간호사 지시 하나를 더해 월초 원문 수는 32개·83개·82개입니다. 0명 수요 행도 생략하지 않습니다.

선택 설정은 `source_manifest.json`에 있습니다. WD 번호는 **선택 가능한 주간 자료의 식별자**이고, 배열의 순서가 실제 1~4주를 결정합니다. 예를 들어 `[6, 2, 9, 1]`은 WD-6을 첫째 주에, WD-2를 둘째 주에 적용합니다.

| 항목 | 현재 처리 |
|---|---|
| 인원·ID·보유 자격·계약 연결 | 원본 그대로. 표시 이름만 `간호사001` 등으로 익명화 |
| 근무조·금지 전환 | 원본 그대로. `Early`와 `Day`를 합치지 않음 |
| 계약의 총 배정·연속근무·휴무·주말 수치 | 원본 그대로. 28일이므로 비례 보정 없음 |
| 날짜·근무조·자격별 최소/목표 인원 | 선택한 WD의 월~일 값을 해당 날짜로 그대로 복사 |
| 시작 직전 근무 이력·누적 카운터 | 선택한 H0를 그대로 복사. `None` 표기만 `OFF`로 정규화 |
| 원본 희망 휴무 | 대상·날짜·근무조·soft 의미를 유지해 한국어 문장 생성 |
| 달력과 정보 공개 방식 | 원본 주간 문제를 28일 전체를 처음부터 아는 월초 편성으로 변형 |
| 병가·경조사·수요 증가·변경·취소 | 프로젝트 추가 사건. 원본에서 관측한 발생률이나 실제 사건이 아님 |

원본 파일은 `INRC2/`에, 원본 문제 정의는 `INRC2.pdf`에 있습니다. `source_manifest.json`이 데이터 생성에 사용할 파일과 순서를 지정합니다.

요청 원문은 `wording.py`의 여러 표현에서 선택합니다. 짧은 메신저체, 일상적인 부탁, 정중한 신청, 담백한 통보를 섞습니다. 예를 들어 병가는 “병가 낼게요”, “저 오늘 병가요”, “병가 신청드립니다”처럼 말하되, 해당 기간의 근무 불가를 함께 명시합니다. 희망 요청은 “가능하면”, “되도록”, “가급적”, “여건이 되면”, “희망 사항” 등으로 필수가 아니라는 뜻을 유지합니다. 날짜·근무조·자격·인원·변경 및 취소 대상도 빠뜨리지 않습니다. 문구 선택은 사건 날짜와 대상자를 뽑는 난수와 분리되어 있어 기존 시드의 사건 조건은 유지되며, 같은 입력의 문구도 항상 같습니다.

날짜와 근무조의 표기도 다양하게 선택합니다. 같은 날짜를 “10일”, “2월 10일”, “10일(수요일)”로, 같은 연속 기간을 “11~13일”, “11일부터 13일까지”, “11일, 12일, 13일”로 표현합니다. 접수일과 맞을 때만 “오늘”, “내일”, “모레”, “내일부터 사흘간”을 사용하며, 기준은 관찰일이 아니라 각 요청의 `received_on`입니다. 근무조는 “나이트”, “Night”, “나이트(Night)”, “Night(나이트)”, “야간” 등으로 쓰고, `Early`와 `Day`를 구분할 수 없는 “D” 표기는 생성하지 않습니다. 날짜나 실제 근무조 자체를 바꾸는 것은 아닙니다.

### 폴더와 파일 역할

```text
data/
├── INRC2/                 INRC-II 원본 Sc/H0/WD/Sol 파일
├── INRC2.pdf              원본 문제 정의·파일 형식
├── source_manifest.json   사용할 원본 데이터셋·이력·주간 순서
├── catalog.json           인스턴스/시나리오 ID → 파일 경로
├── instances/             원본 수치를 옮긴 기본 인스턴스 3개
├── scenarios/             모든 인스턴스에 적용할 공통 시나리오 정의 4개
├── evaluation/            기본 인스턴스의 월초 요청 기대 해석
├── event_templates.json   프로젝트 추가 사건 종류 8개
├── README_forjiho.md      에이전트 데이터 연동 안내
├── README_forsoochan.md   실험 구성·평가·조합 확인 안내
├── preview.py             전체 조합 출력·CSV/JSON 내보내기
├── combinations.csv       시드 0·1·42의 36개 사례 요약
├── combinations.json      동일 사례의 전체 사건과 설정
├── inrc2.py               원본 텍스트 형식 파서
├── instances.py           원본 기반 인스턴스 생성·불러오기·출처 감사
├── wording.py             정보와 조건의 강도를 유지하는 한국어 요청 표현
├── scenarios.py           사건 조합과 날짜별 에이전트 입력 구성
├── normalization.py       에이전트가 해석한 구조화 요청의 정규화·검증
├── validation.py          외부에서 받은 근무표의 hard 조건 검사
├── generate.py            생성 자료 재생성/원본 대응 검사
├── example.py             입력 미리보기. 근무표 생성이나 모의 최적화 없음
└── tests/                 원본 값 대응·정보 공개·요청 처리 테스트
```

JSON은 데이터이고, 같은 이름의 `.py`는 데이터를 다루는 기능입니다. 예를 들어 `instances/`는 인스턴스 저장 폴더, `instances.py`는 생성·로딩 코드입니다. 모두 Python 표준 라이브러리로 동작하며 Python 3.9 이상을 지원합니다.

### instances/를 읽는 법

JSON의 `schema_version`은 **2.0**입니다.

| 필드 | 의미 |
|---|---|
| `instance_id`, `start_date`, `end_date`, `horizon_days` | 사례 ID와 28일 범위 |
| `provenance` | 원본 데이터셋·이력·WD 순서·파일 SHA-256·적용한 변환 |
| `nurses` | 원본 ID·계약 ID·보유 자격·익명 표시 이름 |
| `skills` | 원본 자격 목록: `HeadNurse`, `Nurse`, `Caretaker`, `Trainee` |
| `shifts`, `shift_types` | 원본 근무조 목록과 조별 연속 배정의 soft 범위 |
| `contracts` | 계약별 총 배정·연속근무·연속휴무·주말 조건 |
| `coverage` | 날짜·근무조·**담당 자격**별 최소/목표 인원 |
| `calendar_mapping` | 각 날짜가 어느 원본 WD의 무슨 요일에 대응하는지 |
| `history` | 원본 H0의 누적 배정·근무 주말 수, 직전 근무와 연속일수 |
| `rules` | 하루 한 배정·최소 인원·보유 자격·금지 전환의 hard 조건 |
| `source_objective` | INRC-II S1~S7 비용 정의와 가중치. 아직 계산하거나 최적화하지 않음 |
| `initial_requests` | 월초 수간호사 지시와 원본 희망 휴무의 한국어 표현 |

근무조는 `Early`(얼리), `Day`(데이), `Late`(이브닝), `Night`(나이트)이고 비근무는 `OFF`로 표기합니다. `Early`와 `Day`는 각각 별도의 수요와 전환 규칙을 갖습니다.

예를 들어 30명 사례의 아래 행은 실제 `WD-n030w4-6.txt`의 수요일 값을 옮긴 것입니다.

```json
{"date": "2027-02-03", "shift": "Early", "skill": "Nurse", "minimum": 1, "target": 2}
```

뜻은 **2월 3일 Early에 Nurse 자격을 담당할 사람이 최소 1명, 목표 2명 필요하다**는 것입니다. `target`은 상한이 아닙니다. `HeadNurse` 요구는 별도의 행입니다. 여러 자격을 가진 간호사도 같은 근무에서 단 하나의 자격 수요만 담당합니다. 한 사람을 HeadNurse와 Nurse 양쪽 인원에 동시에 포함하면 안 됩니다.

`history`는 편성 시작 직전의 근무 상태와 누적 카운터입니다. 예를 들어 `last_shift="Night"`, `consecutive_work=5`이면 시작 직전 나이트를 했고 이미 5일 연속 일했다는 뜻입니다. 첫날의 금지 전환과 연속근무 비용 계산에 사용합니다.

### hard와 soft를 구분하기

원본에서 정의한 hard 조건과 soft 비용을 구분합니다.

- **hard H1~H4:** 하루 한 근무, 자격별 최소 인원, 금지 근무 전환, 배정 역할의 필수 자격.
- **soft S1~S7:** 목표 인원 부족, 같은 조/전체 연속근무, 연속휴무, 희망 휴무, 주말 양일 근무 선호, 총 배정 수, 근무 주말 수.

예를 들어 `max_consecutive_work=5`는 원본 계약상 soft 기준입니다. 6일 일하면 원본 비용이 발생하지만, 이 값만으로 hard 위반이나 해 없음이라고 판정하지 않습니다. 원본 희망 휴무도 모두 soft로 유지합니다. 승인된 병가 같은 프로젝트 사건은 추가 hard 조건으로 명시합니다.

원본 비용 가중치는 `source_objective.weights`와 `INRC2.pdf` §2.5에 있습니다. `source_objective`는 원본 비용 정의를 저장하며 최적화 결과를 포함하지 않습니다. 야간 공정성이나 재편성 변경량을 목적함수에 추가할 경우 그 정의와 가중치를 별도로 설정해야 합니다.

### 공통 시나리오 정의와 구체화

`scenarios/`에는 인스턴스·간호사 ID가 없는 공통 정의 4개를 저장합니다. `generate_scenario(instance_id, scenario_id, seed)`가 해당 병동의 명단과 수요를 사용해 구체적인 사건을 생성합니다.

| 시나리오 ID | 공통 조건 | 인스턴스별 선택 |
|---|---|---|
| `single_sick` | 2주차 하루 병가 1명 | 해당 병동 전체 명단에서 1명 |
| `advance_notice` | 2주차 통보, 하루 뒤부터 3일 경조사 | 해당 병동 전체 명단에서 1명 |
| `compound_disruption` | 같은 날 긴급 휴가 1명 + Night/Nurse 최소·목표 인원 각각 1명 증가 | 해당 병동 전체 명단에서 1명 |
| `infeasible_shortage` | 필수 수요가 있는 날 HeadNurse 자격자 전원 근무 불가 | 해당 병동의 실제 HeadNurse 자격자 전체 |

모든 정의는 30·40·50명 인스턴스에 동일하게 적용합니다. 일반 사건의 공개일은 8~14일 중 시드로 선택합니다. 인력 부족 사건은 이 기간 중 HeadNurse 필수 수요가 양수인 날을 선택합니다. 복합 사건은 같은 날 공개합니다.

간호사를 숫자 ID 범위로 제한하지 않습니다. 각 인스턴스의 실제 `nurses` 목록에서 선택하므로 존재하지 않는 사람이 지정되지 않습니다. 40·50명 사례에서도 전체 인원이 대상 후보입니다. 같은 시드는 같은 설정을 재현하지만 병동 간 같은 사람이나 같은 난이도를 뜻하지 않습니다.

`load_scenario(scenario_id)`는 공통 정의를 읽습니다. 생성된 사건에는 `instance_id`, `common_scenario_id`, `seed`, 실제 간호사 ID와 공개 날짜가 들어갑니다. 이를 `get_observation()`에 전달합니다. 전체 사건은 실행자가 보관하고 에이전트에는 그 날짜까지 공개된 관찰만 전달합니다.

자격 인력 부족은 실패 대응용 스트레스 사례입니다. 원본 필수 수요가 양수인데 가능한 자격자가 0명이라는 근거를 실행 시 기대 해석에 생성합니다. 다른 사건의 해 존재는 보장하지 않습니다. 기본 사건 기간과 인원 증가량은 프로젝트 실험 설정이며 원본에서 추정한 사건 통계가 아닙니다.

### evaluation/의 기대 해석

- `evaluation/inrc2_...json`: 월초 요청의 구조화 기대 해석. 근무표 없음.
- 사건별 기대 해석과 인력 부족 근거: `load_expectations(생성된 시나리오)`로 실행 시 생성합니다.
- **문장을 어떻게 해석해야 하는지의 정답이며, 스케줄의 정답은 아닙니다.** 에이전트 입력과 분리하세요.
- `feasibility="not_certified"`는 전체 기간에 대해 가능/불가능을 아직 판정하지 않았다는 뜻입니다. 원본 기반이라는 사실만으로 모든 주간 조합이나 추가 사건이 풀린다고 단정하지 않습니다.

원문은 `request_id`, `received_on`, `speaker`, `text`를 갖습니다. 보존된 원본 요청에는 `origin`과 원본 nurse/shift/weekday를 담은 `source`도 있습니다. **`get_observation()`은 이 구조화 출처 주석을 원문에서 제거해 해석 정답이 미리 노출되지 않도록 합니다.**

기대 해석의 종류는 `planning_instruction`, `preference`, `unavailability`, `coverage_change`, `replace`, `cancel`입니다. 요청에는 대상·날짜·근무조·강도가 들어갑니다. 인원 변화에는 **어떤 자격의 인원인지 `skill`도 필요**합니다.

예: “11~13일 승인 병가”의 기대 해석은 그 날짜들의 모든 원본 근무조를 대상으로 한 `unavailability`, `strength="hard"`입니다. “가능하면 쉬고 싶어요”는 `preference`, `strength="soft"`입니다.

변경 요청 E003이 R001을 대체하면 유효 ID는 E003이 됩니다. 이후 취소는 E003을 참조해야 합니다. 취소·교체한 과거 ID를 다시 취소하면 오류입니다.

### 실행 환경과 빠른 시작

```bash
python3 -m data.generate --check
python3 -m unittest discover -s data/tests -v
python3 -m data.example
```

`generate --check`는 저장된 JSON을 원본에서 다시 구성한 결과와 비교합니다. `data.example`은 월초 입력의 규모·출처·공개 요청 수를 출력합니다.

### 데이터 불러오기와 사건 생성

```python
from data import (audit_instance, load_instance, load_scenario, generate_scenario,
                  get_observation, load_expectations, normalize_requests)

instance = load_instance("inrc2_30n_28d")
assert audit_instance(instance)["valid"]
scenario = generate_scenario(instance["instance_id"], "single_sick", seed=42)
initial_input = get_observation(scenario, "2027-02-01")
# current_roster = my_agent(initial_input)  # 실제 근무표는 에이전트/솔버가 생성
# event_date = scenario["events"][0]["announced_on"]
# next_input = get_observation(scenario, event_date, current_roster)

custom = generate_scenario(instance["instance_id"], [
    {"template_id": "sick_day", "nurse_id": "NU_8"},
    {"template_id": "demand_increase", "on_day": 20,
     "shift": "Night", "skill": "Nurse", "delta": 1},
], seed=42)
control = generate_scenario(instance["instance_id"], [], seed=42)
gold = load_expectations(custom)  # 평가자 전용. 에이전트에 전달하지 않음

parsed = [{"request_id": "new", "kind": "unavailability", "nurse_id": "NU_8",
           "dates": [24], "shifts": ["나이트"], "strength": "hard"}]
normalized = normalize_requests(parsed, {"instance": instance, "as_of": "2027-02-10"})
assert normalized["status"] == "ok"
```

### Python API

| 함수 | 역할 |
|---|---|
| `load_instance(instance_id)` | 등록된 기본 인스턴스를 불러옴 |
| `audit_instance(instance)` | manifest·원본과 모든 필드를 비교. 수치/파일 hash 변경 검출 |
| `load_scenario(scenario_id)` | 병동에 묶이지 않은 공통 시나리오 정의 |
| `generate_scenario(instance_id, event_specs, seed)` | 공통 시나리오 ID 또는 개별 사건 설정 리스트와 시드로 구체적인 사건 생성 |
| `get_observation(scenario, as_of, current_roster=None)` | 공개된 원문·현재 표·고정 배정·수정 가능 날짜 구성 |
| `load_expectations(scenario)` | 생성된 사건과 월초 요청의 기대 해석. 평가용 |
| `normalize_requests(parsed_requests, context)` | 에이전트의 구조화 해석을 정규화·검증 |
| `resolve_requests(requests)` | 접수 순서에 따라 변경·취소를 반영한 유효 요청 반환 |
| `validate_roster(roster, instance, previous_roster=None, as_of=None, requests=None)` | 외부에서 생성한 표의 H1~H4, 과거 고정, 제공한 hard 사건 검사 |

`normalize_requests`는 자유문장 파서/LLM이 아닙니다. 날짜·대상·근무조를 에이전트가 해석한 후 사용합니다. 정수 날짜·ISO 날짜·오늘/내일, 정확한 익명 이름·원본 ID, 얼리/데이/이브닝/나이트를 표준화합니다. `D`, `E`, `주간`은 원본 근무조를 명시하도록 추가 확인을 요구합니다. `status="ok"`일 때만 결과를 적용하세요.

### 근무표 형식과 시간 진행

배정 행은 `{"nurse_id": "HN_0", "date": "2027-02-10", "shift": "Night", "skill": "HeadNurse"}`입니다. 쉬는 날은 `shift="OFF"`, `skill=null`입니다. 매번 모든 간호사·28일을 포함한 전체 표를 사용합니다. 월초 이후 호출에는 에이전트·솔버가 생성한 `current_roster`가 필수이고, 관찰 함수는 표의 형태만 검사합니다. 전체 hard 준수 검사는 `validate_roster`를 별도로 호출하세요.

`get_observation()`은 상태를 저장하지 않습니다. 실행 코드가 현재 날짜와 채택한 근무표를 관리해야 합니다. `current_roster`, `fixed_assignments`, `modifiable_dates`를 이용해 재편성하고, 수정안 검증 시 `previous_roster`와 `as_of`를 함께 전달합니다. 과거는 근무조뿐 아니라 담당 자격도 고정합니다.

`validate_roster`는 전달받은 구조화 요청에 대해 hard 사건 준수 여부를 검사합니다. soft 비용·최적성·해의 존재는 판정하지 않습니다.

생성한 근무표가 있으면 다음처럼 사건 공개 시점의 입력을 확인할 수 있습니다.

```bash
python3 -m data.example --scenario single_sick --as-of 2027-02-10 --roster-file /path/to/current_roster.json
```

### 사건 생성 옵션

사건 설정의 공통 옵션은 `template_id`, `on_day`, `effective_day`, `duration`, `nurse_id`입니다(개인 사건에 적용). 생략한 공개일은 시드로 8~14일에서 선택하고, 영향일은 공개일입니다. 월 경계를 넘거나 공개일 이전 날짜를 적용하면 거부합니다. 취소는 접수 즉시 반영하므로 별도 영향일은 받지 않습니다. `request_change/cancel`은 `target_request_id`로 기존 요청을 참조하며, 생략 시 아직 날짜가 지나지 않은 첫 원본 희망 요청을 대상으로 합니다. 이미 지난 날짜의 요청을 소급 변경·취소하지 않습니다.

같은 시드·설정은 같은 사건을 만들며 실행 중 근무표에는 의존하지 않습니다. 대상이 이미 OFF이면 실제 배정 변경이 필요하지 않을 수 있습니다. 공통 시나리오는 유형·기간·인원 증가량을 정하고 시드는 날짜·대상을 결정합니다. 개별 사건 리스트도 별도로 지정할 수 있습니다.

### 데이터 재생성과 검증

```bash
python3 -m data.generate
python3 -m data.generate --check
python3 -m unittest discover -s data/tests -v
```

원본 선택은 `source_manifest.json`, 사건 템플릿과 공통 시나리오는 `scenarios.py`의 `TEMPLATES`, `COMMON_SCENARIOS`에서 설정합니다. 설정을 수정한 뒤 데이터를 재생성합니다. `audit_instance()`는 manifest와 원본을 기준으로 인스턴스의 수치·출처·파일 해시를 검사합니다.

테스트는 원본 간호사·계약·초기 이력 대응, 1,344개 필요 인원 행의 원본 값 대응, 희망 요청의 날짜·강도 보존, 시드 재현성, 미래 사건 비공개, 요청 변경·취소, 자격별 배정과 과거 고정을 확인합니다. 일별 인원 공급 검사도 수행하며 이는 전체 기간의 해 존재를 증명하는 검사는 아닙니다.

### INRC-II 원본 파일 해석

- `Sc-n030w4.txt`: 공통 자격·근무조·계약·간호사.
- `H0-n030w4-1.txt`: 초기 이력 선택지 1.
- `WD-n030w4-6.txt`: 주간 필요 인원·희망 휴무 선택지 6.
- `Sol-...txt`: 원본 일부 사례의 예시 배정. 최적성은 가정하지 않으며 현재 생성 자료에서 사용하지 않음.
- `INRC2.pdf`: §2.5 hard/soft 구분·가중치, 부록 A 파일 형식, 부록 B 경계 이력 평가.

`FullTime (15,22) (3,5) (2,3) 2 1`은 총 배정 15~22, 연속근무 3~5, 연속휴무 2~3, 근무 주말 최대 2, 주말 양일 근무 선호를 뜻합니다. `Any`는 모든 근무를 피하고 싶은 soft 요청입니다. `None`은 직전 비근무 상태입니다.

원본의 출처와 배포 조건은 제공된 설명서에서 확인할 수 있습니다.
