# bench/ — 3축 통합 벤치마크와 실험 결과 비교

담당: 벤치마크 담당 (이 폴더는 담당자만 수정)

`data/`, `rag/`, `agent/`, `solvers/`를 세 가지 독립 축으로 통합 평가합니다.

1. **축 1. 스케줄 품질·운영 벤치마크 (`run_bench.py`, `solver_bench.py`)**
   - INRC-II 28일 2단계(월초 최초 편성 → 2주차 사건 재편성)에서 Hard 유효율, Soft 비용(S1~S7), Oracle 대비 Optimality Gap %, 변경 칸 수, 불가능성 탐지율, 시간·토큰 Trade-off 및 솔버 백엔드(CP-SAT vs Gurobi) 비교
2. **축 2. NL4OPT 스타일 모델 설계 벤치마크 (`nl4opt_bench.py`, `nl4opt_cases.json`)**
   - 자연어 → 구조화 요청 추출(`Precision / Recall / F1`) + `ModelSpec` 선언 정확도(`Declaration Accuracy`, `change_cap`, `fairness`, 가중치 변경) + 원문 Quote Grounding율 + 모호/잘못된 입력 가드레일 점검
3. **축 3. RAG 검색·근거 활용 벤치마크 (`rag_bench.py`)**
   - Level A (Standalone v3 검색: `Hit@k`, `EvidenceRecall@k`, `MRR`) + Level B (End-to-End 에이전트의 시나리오별 핵심 Chunk 도달률 & `ModelSpec.evidence` 인용 충실도/환각률) + Level C (v4 자연어·한시 병원 내규 필터링 및 스케줄 영향 재현)

## 구성

```
bench/
├─ interface.py        agent/ 및 baseline 공통 반환 스키마 (StageResult)
├─ evaluator.py        Hard(validate_roster) + Soft(S1~S7) + 변경 칸 수 + NL 해석 정확도 채점기
├─ oracle_cpsat.py     완전한 S1~S7 모델 기반 CP-SAT / Gurobi Oracle 솔버
├─ oracle_gurobi.py    (레거시) Gurobi 직접 MIP Oracle
├─ solver_bench.py     CP-SAT vs Gurobi 백엔드 비교
├─ run_bench.py        축 1: 2단계 스케줄링 벤치마크 & 실패 분석 (`oracle`, `agent`, `agent_no_rag`, `agent_no_retry`, `agent_offline`, `llm_only`, `greedy`)
├─ nl4opt_cases.json   축 2: NL4OPT 스타일 18개 평가 문항
├─ nl4opt_bench.py     축 2 실행기
├─ rag_bench.py        축 3 실행기 (Standalone + E2E Grounding)
├─ plot_results.py     결과 차트(`results/figures/`) 및 통합 리포트(`results/ALL_BENCHMARKS_REPORT.md`) 생성
├─ baselines/          Greedy, LLM-only 베이스라인
├─ tests/              단위 테스트
└─ results/            최종 비교표, 차트, 실패 분석 리포트
```

## 실행 방법 (레포 최상위 폴더)

### 오프라인 점검 (API 키 불필요)

```powershell
# 0. 단위 테스트
python -m unittest discover -s bench/tests -v

# 1. 솔버 백엔드 비교 (CP-SAT vs Gurobi)
python -m bench.solver_bench --time-limit 60 --save-results

# 2. 축 1: 스케줄 벤치마크 (Oracle vs 오프라인 에이전트 vs Greedy)
python -m bench.run_bench --runners oracle agent_offline greedy --instances inrc2_30n_28d --seeds 42 --time-limit 60 --save-results

# 3. 축 2: NL4OPT 모델 설계 벤치마크
python -m bench.nl4opt_bench --mode offline --save-results

# 4. 축 3: RAG 검색 & E2E 근거 활용 벤치마크
python -m bench.rag_bench --mode offline --save-results

# 5. 통합 차트 및 리포트 생성
python -m bench.plot_results
```

### 실제 LLM 본실험 (`.env`에 `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` 설정 후)

```powershell
python -m bench.run_bench --runners oracle agent agent_no_rag agent_no_retry llm_only greedy --instances inrc2_30n_28d inrc2_40n_28d inrc2_50n_28d --seeds 42 --time-limit 60 --save-results
python -m bench.nl4opt_bench --mode live --save-results
python -m bench.rag_bench --mode live --save-results
python -m bench.plot_results
```

자세한 `agent/` 연동 규격은 [README_forjiho.md](README_forjiho.md)를 참고하세요.
