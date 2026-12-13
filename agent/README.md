# agent/ — 에이전트 구축

담당: 에이전트 담당 (이 폴더는 담당자만 수정)

파이프라인 설계: [PIPELINE.md](PIPELINE.md) (처리 흐름, 실패 처리, 벤치마크 연동, 파일 위치)

## 실행 (레포 최상위 폴더에서)

```powershell
python -m unittest discover -s agent/tests -v        # API 없이 파이프라인과 데모의 되묻기·승인 점검
python -m agent.pipeline                             # PIPELINE.md의 흐름도(Mermaid) 출력
python -m bench.run_bench --runners agent --instances inrc2_30n_28d --scenarios single_sick --seeds 42
```

솔버 라이선스 없이 모두 돌아갑니다 (기본 솔버 CP-SAT). Oracle과 비교하려면 `--runners oracle agent`로 실행하며, Oracle에는 Gurobi 라이선스가 필요합니다.

벤치마크 실행 함수는 `agent.pipeline.run_agent`입니다.

```python
from agent.pipeline import run_agent
res = run_agent(observation, None, 15.0, use_rag=True, max_retries=2)   # bench.interface.StageResult
```

- `use_rag=False`: 지식 검색 없이 실행
- `max_retries=0`: 재해석·재구성 없이 한 번에 끝나는 고정 파이프라인
- `gold_requests`(두 번째 인자)는 받더라도 쓰지 않습니다.

## `.env` (값은 각자 넣기)

```
LLM_PROVIDER=google_genai        # 개발: Gemma (무료 등급 키, 합성 데이터만)
LLM_MODEL=gemma-4-26b-a4b-it
LLM_THINKING=minimal
# LLM_PROVIDER=openai            # 평가: GPT-6 Luna
# LLM_MODEL=gpt-6-luna
LLM_API_KEY=...
SOLVER=cpsat                     # 기본 솔버: cpsat / gurobi / cplex
AGENT_BATCH=30                   # 해석 한 번에 넣는 요청 수
AGENT_CONCURRENCY=3              # 해석 묶음 동시 호출 수
LLM_PRICE_IN_PER_M=0             # 비용 추정용 (100만 토큰당 달러)
LLM_PRICE_OUT_PER_M=0
```

## 현재 한계

- 시험(`agent/tests`)의 가짜 LLM은 현재 데이터의 고정 문장만 읽습니다. 흐름과 규약 확인용이며 해석 품질을 뜻하지 않습니다.
- 데모(`demo/`)는 같은 그래프를 데모 모드로 씁니다. 사용법: [demo/README.md](../demo/README.md)
