# solvers/ — 솔버 실행

담당: 에이전트 담당 (이 폴더는 담당자만 수정)

## 사용법

```python
from solvers import Model, Row, solve
m = Model()
m.add_var("x"); m.add_var("y")
m.add_row(Row("c1", [("x", 1), ("y", 1)], ">=", 1, group="demo"))
m.objective = [("x", 2), ("y", 3)]
r = solve(m, "cpsat", time_limit=20)      # "cpsat" / "gurobi" / "cplex"
r.status, r.objective, r.values, r.slack
```

- `ir.py`: 솔버 공통 모델. 정수 변수, 선형 제약, 최소화 목적.
  `soft=True`인 제약은 위반량(slack) × `weight`를 목적함수에 더합니다.
- `backends.py`: 같은 모델을 Gurobi / CPLEX(docplex) / CP-SAT로 풉니다.
  - 상태: `OPTIMAL` / `FEASIBLE` / `INFEASIBLE` / `TIMEOUT` / `ERROR`
- 에이전트는 `ERROR`(라이선스·크기 제한)면 CP-SAT로 바꿔 다시 풉니다.

## 라이선스

- 솔버 라이선스는 없어도 됩니다. 기본 솔버 CP-SAT(OR-Tools)는 라이선스가 필요 없고, 에이전트·데모·시험은 이것만으로 돌아갑니다.
- Gurobi나 CPLEX가 없거나 라이선스 버전이 맞지 않으면, 에이전트는 CP-SAT로 바꿔 다시 풉니다.
- Gurobi를 직접 쓰려면(벤치마크 Oracle 포함) `gurobipy` 버전이 라이선스 버전과 같아야 합니다. 예: 라이선스가 13이면 `pip install "gurobipy>=13,<14"`.
- pip로만 설치한 `cplex`는 체험판이라 변수·제약 1000개 제한이 있습니다. INRC-II 병동 모델은 변수가 2만~3만5천 개라 체험판으로는 못 풉니다.
- CPLEX Studio 정식판이 설치되어 있으면, 가상환경에서 아래 명령으로 정식판 엔진을 연결합니다(경로는 설치 위치에 맞게 바꿉니다).
  `docplex config --upgrade "C:\Program Files\IBM\ILOG\CPLEX_Studio222"`
- 라이선스 파일(`gurobi.lic` 등)은 레포에 올리지 않습니다.
- Gurobi 라이선스 경로가 기본 위치가 아니면 `.env`의 `GRB_LICENSE_FILE`에 적습니다.

확인 결과: INRC-II 1단계(신규 편성) 모델, 시간 제한 15초. 숫자는 벤치마크 평가기의 soft 비용이며 낮을수록 좋습니다. 세 솔버 모두 필수 조건 위반이 없는 근무표를 냈습니다.

| 병동 | 모델 크기 | CP-SAT | Gurobi 13 | CPLEX (Studio 22.1.2) |
|---|---|---|---|---|
| 30명 | 변수 약 2만, 제약 약 2만 | 2,785 | 3,085 | 6,690 |
| 50명 | 변수 약 3만5천, 제약 약 3만3천 | 3,770 | 50,455 | 43,335 |

그래서 `.env`의 기본 솔버는 `SOLVER=cpsat`입니다.
