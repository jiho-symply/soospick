# 에이전트로 벤치마크 돌릴 때 주의사항 (에이전트 담당 → 벤치마크 담당)

`bench/run_bench.py`로 에이전트 러너(`agent`, `agent_no_rag`, `agent_no_retry`)를 GPT-6 Luna로 돌릴 때 확인할 점입니다. 2026-12-13 기준, `main`의 `28e93a6` 이후 코드에서 확인했습니다.

## 1. 실행 전 준비

- **최신 코드를 받으세요.** `agent/llm.py`가 `28e93a6` 이전이면 Luna 호출이 모두 실패합니다(temperature 0을 보내서 400 오류).
- **`.env`를 각자 채우세요.** `.env`는 커밋하지 않습니다.

  ```
  LLM_PROVIDER=openai
  LLM_MODEL=gpt-6-luna
  LLM_API_KEY=<각자 받은 키>
  ```

  | 변수 | Luna에서 |
  |---|---|
  | `LLM_TEMPERATURE` | 비워 두세요. Luna는 기본값만 받습니다. 값을 넣으면 400 오류가 납니다. |
  | `LLM_THINKING` | Gemma 전용이라 Luna에서는 무시됩니다. |
  | `LLM_REASONING` | 선택. `low` / `medium` / `high`. 비우면 모델 기본값을 씁니다. 실험 중에 바꾸면 결과를 비교할 수 없으니 한 값으로 고정하세요. |
  | `LLM_PRICE_IN_PER_M`, `LLM_PRICE_OUT_PER_M` | 100만 토큰당 가격(USD). 넣어야 `cost_usd` 열이 채워집니다. 비우면 0입니다. |

## 2. 실행 명령

```powershell
# 빠른 확인: 30명 병동, 시드 42, Oracle과 비교
python -m bench.run_bench --runners oracle agent --instances inrc2_30n_28d --seeds 42

# 전체 36개 사례 (병동 3 × 시나리오 4 × 시드 3)
python -m bench.run_bench --runners oracle agent agent_no_rag agent_no_retry greedy --seeds 0 1 42
```

- `--seeds`를 빼면 시드 42만 돌아서 12개 사례가 됩니다.
- **`--time-limit`은 기본값(60초)을 쓰세요.** 15초로 돌려 보니 정답 Oracle도 좋은 해를 못 찾아서, 오프라인 에이전트의 격차가 −25.8%로 나왔습니다. 시간 제한이 짧으면 격차 비교가 의미 없습니다.
- `--time-limit`은 **솔버 시간**입니다. 에이전트의 `elapsed_sec`에는 LLM 호출 시간도 들어가서 시간 제한보다 깁니다.

## 3. 시간과 토큰 (관측값, 시간 제한 15초)

| 사례 | 단계 | 시간 | 토큰 (입력+출력) | 해석 일치 |
|---|---|---|---|---|
| 30명 · single_sick · 42 | 1단계 | 27.5초 | 단계당 평균 약 9,100 | 100% |
| 30명 · single_sick · 42 | 2단계 | 20.9초 | 〃 | 100% |
| 30명 · compound_disruption · 42 | 1단계 | 37.8초 | 13,458 + 2,574 | 30/31 |
| 30명 · compound_disruption · 42 | 2단계 | 21.4초 | 7,176 + 654 | 32/33 |

- 60초 제한에서는 단계마다 솔버 시간이 최대 60초 늘어납니다. 그래서 LLM 러너 하나로 36개 사례를 돌리면 1시간 반 안팎이 걸릴 수 있습니다.
- 40·50명 병동은 아직 재 보지 않았습니다. 요청이 많아서 토큰과 시간이 더 듭니다.

## 4. 결과 저장

- `--save-results` 없이 돌리면 요약은 화면에 나오고, 세부 기록은 `outputs/bench_inrc2_<시각>.json`에 저장됩니다. 이 폴더는 git에서 제외됩니다.
- `--save-results`를 붙이면 `bench/results/inrc2_summary.csv`, `inrc2_summary.md`, `failure_analysis.md`를 덮어씁니다.
- 데모의 "벤치마크 사례" 탭은 `bench/results/*.csv`에서 `runner == "oracle"` 행을 찾아 비교합니다. 저장할 때 Oracle도 함께 돌려 Oracle 행이 남게 해 주세요.

## 5. 실패로 기록되는 경우

- **API 오류:** 에이전트는 일시적 오류(429, 503)를 몇 번 다시 시도합니다(`agent/llm.py`). 그래도 안 되면 그 단계를 `status="error"`로 반환합니다. 결과 JSON의 `message`에 원인이 남습니다.
- **API 한도 공유:** 같은 키를 데모 공유 링크에서도 쓰면 한도를 나눠 씁니다. 실험 중에는 데모를 쓰지 않는 편이 안전합니다.
- **해석 기억:** 같은 사례의 2단계는 1단계에서 해석한 요청을 다시 해석하지 않습니다. `run_bench.py`가 러너와 사례가 바뀔 때마다 `_reset_agent_sessions()`로 비우므로, 사례끼리는 섞이지 않습니다.
- **`agent_offline`:** LLM 대신 규칙으로 데이터 문장 형식만 읽습니다. 해석 정확도가 높게 나와도 실제 성능이 아니니, 비교표에서는 "LLM 없음" 기준선으로만 쓰세요.

## 6. 벤치마크 쪽에서 확인 부탁드릴 것

1. **`llm_only` 기준선(`bench/baselines/llm_only.py`)은 Luna로는 실패할 것으로 보입니다.** 돌려 보지는 않았고, 코드를 보고 판단했습니다.
   - `"temperature": 0.0`을 보냅니다. Luna는 이 값을 400 오류로 거절합니다.
   - 응답 대기 시간(`urlopen(..., timeout=time_limit)`)이 솔버 시간 제한과 같습니다. 근무표 전체를 생성하는 데는 그보다 오래 걸릴 수 있습니다.
   - 고친다면 temperature를 빼고, 대기 시간을 따로(예: 300초) 두는 방법이 있습니다.
2. **`bench.tests.test_bench`의 `test_rag_level_c_v4_policies`가 실패합니다** (`len(df_cov)`가 0, 4를 기대). `91f4060`만으로 돌려도 똑같이 실패해서, 에이전트 변경과는 무관합니다.
3. **2단계 격차 기준이 데모와 다릅니다.**
   - 벤치마크는 이제 에이전트의 1단계 표에서 출발한 Oracle과 비교합니다(same base).
   - 데모 탭은 아직 저장된 Oracle 2단계 행과 비교합니다. 이 행은 Oracle 자신의 1단계 표에서 출발한 결과입니다.
   - 그래서 데모 화면의 2단계 격차는 이 표의 값과 다를 수 있습니다.
