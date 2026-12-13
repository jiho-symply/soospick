# 간호사 근무표 RAG

`rag/`는 간호사 근무표를 편성하거나 재편성할 때 Agent에 모델링 근거를 제공한다. 일반 지식 54개와 별도 가상 내규 레코드 15개를 제공한다.

| 작업 | 사용할 곳 |
|---|---|
| 기존 Agent가 사용하는 일반 근거 검색 | [Agent 검색 연결](../agent/evidence.py), [`build_modeling_context()`](integration.py) |
| 병원·날짜별 승인된 내규 검색 | [`retrieve_policy()`](policies.py), [카탈로그](synthetic_policies.json) |
| 자연어·내규 검색 평가 | [질문과 정답 근거 ID](evaluation_queries_v4.json), [평가 결과](RESULTS_V4.md) |
| 내규 작성·개정 | [공개 출처와 가상 내규 작성 예시](POLICY_SOURCES_V4.md) |

## 바로 실행

저장소 최상위에서 실행한다. 기본 Sparse 검색, RAG 단위 테스트, 검색 평가는 API 키 없이 실행할 수 있다.

```bash
python -m rag.retriever "승인된 병가로 근무를 못하게 되었어" --top-k 5 --mode rerostering
python -m unittest discover -s rag/tests
python -m rag.evaluate_v4 --output outputs/rag_v4_temporary_policy
```

`retrieval.csv`에서 질문별로 반환된 근거 ID를 확인하고 `summary.json`에서 방법별 점수를 확인한다. 기존 개발 질문 24개는 `python -m rag.evaluate --method sparse --k 10`으로 재현한다. Dense·Hybrid 실행 방법은 [v3 평가 문서](RETRIEVAL_V3.md)를 참고한다.

## Agent에서 사용하는 두 가지 검색

**일반 지식**은 INRC-II 제약, 재편성, 최적화 예시, 요청 해석 규칙을 다룬다. 현재 Agent는 요청 해석 시 질의당 `k=3`, 모델 작성 시 `k=4`로 검색한다. 편의 API의 기본값은 Sparse, 질의당 `k=10`이다. `context_ids`는 근거 추적에 쓰고, 모델용 `context`는 기본 필수 규칙과 중복 제거된 검색 결과를 포함한다.

**가상 내규**는 병원과 시행일이 확인된 경우 별도로 조회한다. 다음 코드는 하나병원의 2027년 2월 20일 야간 근무에 적용되는 승인 공지를 조회한다.

```python
from rag.policies import format_policy_context, retrieve_policy

result = retrieve_policy(
    "이번 토요일 나이트에 책임 선생님 몇 분 잡아요?",
    hospital_id="HANA",
    rule_key="night_head_nurse_minimum",
    observed_on="2027-02-19",  # 그날까지 공개된 문서만 조회
    applies_on="2027-02-20",   # 내규가 적용될 근무 날짜
)
print(result["status"], [hit["id"] for hit in result["hits"]])
print(format_policy_context(result))
```

예상 결과는 `candidates`, `HANA-night_head_nurse_minimum-r2`, 최소 2명이다. 결과에는 레코드 ID, 조항 원문, 판·시행 구간, 출처, 카탈로그 SHA가 들어 있다. `no_evidence`이면 근거가 없고, `needs_clarification`이면 적용할 승인 조항이 충돌하므로 확인을 요청한다.

팀 Agent에는 일반 검색이 연결되어 있다. 가상 내규를 연결할 때는 Agent가 확인한 병원·조항 키·조회일·근무일을 전달하고, 승인된 근거의 값과 실제 instance를 검증한 뒤 수요 변경으로 반영한다. 예를 들어 기존 최소 1명에서 승인 내규 최소 2명으로 바뀌면 `coverage_change.delta`는 `+1`이다. 같은 날짜·근무조·자격에 접수된 다른 수요 변경과 함께 적용할 경우 중복 반영 여부를 확인한다. [기존 일반 검색 연동](AGENT_INTEGRATION_V3.md) · [내규 연동 및 평가 상세](README_V4.md)

## 한시 내규와 근무표 검증

가상 하나병원은 2월 18일에 승인 공지를 공개한다. 2월 20~21일에만 야간 책임간호사를 최소 2명 배치하며, 22일부터 기본 조항인 최소 1명이 다시 적용된다. 카탈로그는 문서 공개일과 근무 적용일을 별도로 저장한다. 초안과 타 병원의 규정은 검색에서 제외한다.

| 같은 2월 20일 근무와 같은 결원을 조회 | 선택된 내규 | 모델 결과 |
|---|---:|---|
| 공지 공개 전 | 최소 1명 | 가용 자격자 1명으로 편성 가능 |
| 공지 공개 후 | 최소 2명 | 가용 자격자가 1명이므로 실행 가능한 근무표 없음 |

아래 데모는 SciPy/HiGHS와 팀 모델의 하드 제약, `data.validate_roster()`를 사용한다. 검색한 내규를 테스트 코드가 직접 전달해 스케줄에 미치는 영향을 재현한다. 자연어에서 날짜를 해석해 내규를 자동 반영하는 Agent 연결은 별도 작업이다.

```bash
python -m pip install scipy pydantic
python -m rag.evaluate_policy_coverage
```

한시 내규 평가에서 정답판 Top-1은 병원·조항 필터 기준 **4/8**, 공개·승인·시행 필터를 포함하면 **8/8**이었다. 내규 근거가 없는 2건은 모두 후보를 반환하지 않았다. 일상어 16문항의 전체 필수 근거 검색은 현재 Agent 설정 `k=3`에서 7/16, `k=5` 실험에서 15/16이었다. 수치는 같은 작성자가 만든 검색 평가셋의 결과다. [전체 결과](RESULTS_V4.md)

## 이전 버전

- [v3 KB 구성과 작업 기록](KNOWLEDGE_V3.md) · [문헌과 근거](LITERATURE_V3.md) · [검색 실험](RETRIEVAL_V3.md)
- [v1·v2 사용법과 실험 기록](README_HISTORY.md)
