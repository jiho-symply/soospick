# soospick

수쌤 저 크리스마스에 쉬고 싶어요^^

자연어로 입력한 요구사항을 최적화 모델로 바꾸고 솔버로 풀어 간호사 근무표를 만드는 Agent.
IDO6005 Industrial Agentic AI 텀프로젝트 (시스템 모델링 및 최적화 연구실).

## 역할 분담

| 역할 | 맡은 일 | 작업 폴더 |
|---|---|---|
| 데이터 담당 | 데이터 구축 | `data/` |
| 에이전트 담당 | 에이전트 구축 (LCEL + Tool + LLM API), 솔버 연동, 시연 | `agent/`, `solvers/`, `demo/` |
| RAG 담당 | RAG 구축 | `rag/` |
| 벤치마크 담당 | 벤치마크 + 실험 결과 비교 | `bench/` |

**각자 자기 폴더에서만 작업합니다.** 자세한 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md)를 보세요.

## 폴더 구조

```
soospick/
├─ data/       데이터: 간호사·근무 인스턴스, 자연어 요구사항 예시
├─ rag/        RAG: 모델링 지식·근무 규칙 문서와 검색
├─ agent/      에이전트: LCEL/LangGraph 흐름, LLM 호출, Tool 연결
├─ solvers/    솔버 실행: Gurobi / CPLEX / CP-SAT
├─ bench/      벤치마크: 시나리오, 비교 기준(Baseline), 실험 결과
├─ demo/       Gradio 로컬 시연
├─ outputs/    실행 결과·로그 저장 위치 (git에 올라가지 않음)
├─ requirements.txt
├─ .env.sample
└─ CONTRIBUTING.md
```

데이터, RAG, 솔버는 에이전트가 가져다 쓰는 부품입니다.
각 폴더는 에이전트가 import해서 부를 수 있는 함수 형태로 결과물을 제공합니다.
폴더별 할 일은 각 폴더의 `README.md`에 있습니다.

## 설치

Python 3.11 권장.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

- 새 라이브러리를 쓰면 같은 커밋에서 `requirements.txt` 자기 구역에 이름을 추가합니다(`CONTRIBUTING.md` 2절).

- 환경변수: `.env.sample`을 복사해 `.env`를 만들고 값을 채웁니다. `.env`는 git에 올라가지 않습니다.
- 솔버 라이선스:
  - Gurobi와 CPLEX는 pip 설치만 하면 크기 제한판으로 동작합니다.
  - 큰 문제를 풀려면 각자 PC에 학생용 라이선스를 설치합니다.
  - 라이선스 파일은 레포에 올리지 않습니다.
- 모든 명령은 레포 최상위 폴더에서 실행합니다.

## 실행

```powershell
python -m unittest agent.tests.test_pipeline   # API 없이 에이전트 흐름 점검
python -m demo.app                             # Gradio 시연 → http://127.0.0.1:7860
```

자세한 내용: [agent/README.md](agent/README.md), [demo/README.md](demo/README.md), [solvers/README.md](solvers/README.md)
