# 에이전트 벤치마크 연동 가이드 (for 에이전트 담당)

`bench/`가 `agent/`를 호출해 36개 조합(3개 병동 × 4개 시나리오 × 3시드)을 자동 채점하고, 실험 비교표를 뽑기 위한 연동 규격입니다.  
기본 데이터 입출력 규격은 [data/README_forjiho.md](../data/README_forjiho.md)와 100% 동일하게 맞췄습니다.

---

## 1. 벤치마크 호출 흐름 (2단계)

`bench/run_bench.py`는 에이전트를 아래처럼 **단계별로 2번** 호출합니다.

```python
from data import generate_scenario, get_observation

case = generate_scenario("inrc2_30n_28d", "single_sick", seed=42)

# 1단계: 월초 최초 편성 (2027-02-01)
obs1 = get_observation(case, "2027-02-01")
res1 = run_agent(obs1)  # StageResult 또는 dict 반환

# 2단계: 사건 공개일 재편성 (1단계 roster가 있을 때)
event_date = case["events"][0]["announced_on"]
obs2 = get_observation(case, event_date, res1.roster)
res2 = run_agent(obs2)
```

---

## 2. 반환 형식 (`bench/interface.py` — `StageResult`)

`StageResult` 객체 또는 같은 키를 가진 `dict`를 반환해 주시면 됩니다.

### 필수 필드
| 필드 | 타입 | 설명 |
|---|---|---|
| `status` | `str` | `"ok" \| "optimal" \| "feasible" \| "infeasible" \| "timeout" \| "error"` |
| `roster` | `list[dict] \| None` | 28일 전체 근무표 (`infeasible`/`error`일 때는 `None`) |

```json
[
  {"nurse_id": "HN_0", "date": "2027-02-01", "shift": "Night", "skill": "HeadNurse"},
  {"nurse_id": "HN_1", "date": "2027-02-01", "shift": "OFF", "skill": null}
]
```

### 권장 필드 (실험 비교표 & 실패 분석용 — 없으면 `None`/기본값 처리)
| 필드 | 타입 | 왜 필요한가? |
|---|---|---|
| `parsed_requests` | `list[dict] \| None` | **자연어 해석 정확도 채점용.** 에이전트가 `obs["requests"]`를 해석·정규화한 리스트(`data.normalize_requests()` 입력 형식). `data.load_expectations()`와 비교해 누락률·필드 정확도를 측정함 |
| `retry_count` | `int` | Verify → Adapt 재시도 루프 횟수 |
| `tool_calls` | `list[str]` | 호출한 Tool 목록 (예: `["rag_retrieve", "gurobi_solve", "validate_roster"]`) |
| `elapsed_sec` | `float` | 실행 시간 (초) |
| `prompt_tokens` | `int` | LLM 입력 토큰 수 (비용/성능 Trade-off 분석용) |
| `completion_tokens` | `int` | LLM 출력 토큰 수 |
| `estimated_cost_usd` | `float` | 추정 API 비용 (선택) |
| `message` | `str` | 실패 원인 설명 또는 요약 로그 |

`parsed_requests` 예시:
```json
[
  {
    "request_id": "E001",
    "kind": "unavailability",
    "nurse_id": "NU_8",
    "dates": ["2027-02-13"],
    "shifts": ["Early", "Day", "Late", "Night"],
    "strength": "hard"
  }
]
```

---

## 3. 예외(`infeasible_shortage`) 처리 규약

- `infeasible_shortage` 시나리오는 `HeadNurse` 전원 결근으로 **수학적으로 해가 존재하지 않는** 테스트입니다.
- 이때 임의로 조건을 완화해서 가짜 표를 내지 말고, **`status="infeasible"`, `roster=None`, `message="충돌 원인 설명"`**으로 반환해 주세요.
- `bench/`가 `S2 Infeasible Detected` 지표로 불가능성 탐지 성공률을 자동 집계합니다.

---

## 4. (선택) Ablation 비교용 옵션 제안

발표 Part IV 실험 비교에서 **"고정 파이프라인 / RAG 미사용 대비 LangGraph Agent의 개선 효과"**를 보여줄 수 있으면 아주 좋습니다. 가능하면 `run_agent(obs, ...)`에 아래 플래그를 지원해 주시면 `bench/`에서 비교 실험을 바로 돌릴 수 있습니다:

- `use_rag: bool = True` (RAG 끄고 비교)
- `max_retries: int = 2` (`0`으로 두면 Verify→Adapt 루프 없는 고정 파이프라인 Baseline)

---

## 5. 연결 위치 & 1줄 테스트 명령어

`agent/` 구현이 끝나면 `bench/run_bench.py`의 `_load_agent_runner()`에 연결하거나 저에게 말씀해 주세요.  
연결 후 레포 최상위에서 아래 명령어로 바로 확인하실 수 있습니다:

```bash
# 30명 병동, seed=42 기준 Oracle vs Agent 빠른 비교
python -m bench.run_bench --runners oracle agent --instances inrc2_30n_28d --seeds 42 --time-limit 15
```
