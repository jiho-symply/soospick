# bench/ — 벤치마크와 실험 결과 비교

담당: 벤치마크 담당 (이 폴더는 담당자만 수정)

`data/`의 **INRC-II 28일 2단계 편성(월초 최초 편성 → 2주차 사건 공개 후 재편성)** 규격에 맞춘 독립 평가·Oracle·베이스라인·실험 실행기입니다.

## 구성

```
bench/
├─ interface.py      agent/ 및 baseline 공통 반환 스키마 (StageResult)
├─ evaluator.py      Hard(validate_roster) + Soft(S1~S7) + 변경 칸 수 + NL 해석 정확도 채점기
├─ oracle_gurobi.py  Gurobi 기반 INRC-II 28일 Oracle 솔버
├─ baselines/
│  ├─ greedy.py      규칙 기반 Greedy 휴리스틱 (MILP·NL 해석 없음)
│  └─ llm_only.py    LLM 직접 편성 스켈레톤 (.env LLM_API_KEY 필요)
├─ tests/
│  └─ test_bench.py  평가기·Oracle·Greedy 단위 테스트
├─ run_bench.py      2단계 일괄 실험 실행기 (Stage 1 -> Stage 2)
└─ results/          최종 비교 결과 표 (CSV / Markdown)
```

## `agent/` 연동 규격 (`bench/interface.py`)

자세한 연동 예시와 필수/권장 필드는 [에이전트 연동 가이드 (README_forjiho.md)](README_forjiho.md)를 참고하세요.

`data.get_observation()` 입력을 받아 실행한 뒤 `StageResult` 형식으로 반환해 주세요.

- `roster`: `[{"nurse_id": str, "date": "YYYY-MM-DD", "shift": str, "skill": str | None}, ...]` (`data/README_forjiho.md`와 동일)
- `status`: `"ok" | "optimal" | "feasible" | "infeasible" | "timeout" | "error"`
- `parsed_requests`: 에이전트가 자연어로부터 해석·정규화한 요청 리스트 (`evaluate_parsed_requests()`로 정확도·누락률 독립 채점)
- `retry_count`, `tool_calls`, `elapsed_sec`, `prompt_tokens`, `completion_tokens`, `estimated_cost_usd`

## 실행 방법

레포 최상위 폴더에서 실행합니다.

```bash
# 단위 테스트
python -m unittest discover -s bench/tests -v

# 30명 병동, seed=42 기준 Oracle vs Greedy 비교
python -m bench.run_bench --runners oracle greedy --instances inrc2_30n_28d --seeds 42 --time-limit 15 --save-results

# 전체 3병동(30/40/50명) × 4시나리오 × 3시드 (36조합) 실행 및 저장
python -m bench.run_bench --runners oracle greedy --seeds 0 1 42 --time-limit 15 --save-results
```

- 상세 JSON 로그는 git 제외 폴더인 `outputs/`에 저장됩니다.
- `--save-results` 지정 시 `bench/results/inrc2_summary.csv`와 `bench/results/inrc2_summary.md`가 생성됩니다.
