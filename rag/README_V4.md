# RAG v4 · 자연어 근거 검색과 내규 개정판 추적

최신 main `7475bdb`의 [팀 벤치](https://github.com/jiho-symply/soospick/tree/38b71f8e2af8895c5972c04c1f565154c91f31bb/bench)는 스케줄, 자연어→모델, RAG를 세 축에서 평가한다. RAG 축은 기존 v3 질문의 독립 검색과 Agent 시나리오별 근거 도달 여부를 다룬다. v4는 이 평가를 보완하는 **RAG 검색 테스트**다.

- **일상어 검색**. 근무 채팅체 16문항에서 필수 Chunk ID를 얼마나 회수하는지 측정한다. 동일한 Agent 검색 함수를 읽기 전용으로 사용해 `k=3,5,8`을 비교한다.
- **개정판 검색**. 가상 병원 HANA/DURI 내규의 15개 레코드와 24문항을 사용한다. 각 질문에는 적격한 판 ID 또는 근거 없음 레이블만 있다. 만료판, 초안, 다른 병원 판, 아직 공개되지 않은 판이 후보에 섞이는지도 기록한다.
- **적용 범위 추적**. 결과에 병원·조항 키·관찰일·시행일·판 ID·출처 절·카탈로그 SHA를 남긴다. 유효한 조항 간 우선순위가 확인되지 않으면 `needs_clarification`을 반환한다.

요청 구조화 채점과 `ModelSpec` 값 검증은 팀의 NL4OPT 축, 스케줄 품질은 팀의 스케줄 축에서 담당한다. RAG 검색과 별도의 LLM 인용 평가는 팀의 RAG 축 Level B에서 다룬다. 공개 규칙이나 실제 병원 자료는 가상 내규 카탈로그에 포함하지 않았다.

공개 지침의 출처, 변경 상한 개정, 주말 야간 책임간호사 배치에 적용되는 한시 공지는 [내규 출처와 개정판 검색 예시](POLICY_SOURCES_V4.md)에 기록했다. 같은 main의 `data/wording.py`는 팀의 운영 예시를 다양화하고, 여기서는 별도의 RAG 근거 검색 문항을 사용한다.

## API

```python
from rag.policies import format_policy_context, retrieve_policy

result = retrieve_policy(
    "이번 재편성에서 표를 몇 칸까지 조정해도 될까요?",
    hospital_id="HANA",
    rule_key="change_cap",
    observed_on="2027-02-18",
    applies_on="2027-02-18",
)
print(format_policy_context(result))
```

호출자가 확인된 병원과 조항 키를 전달한다. 승인·공개된 자료만 대상으로 하며 시행 구간은 시작 포함·종료 제외다. 검증된 카탈로그를 원자적으로 교체하면 다음 질의부터 새 SHA로 조회한다. 내규는 별도 카탈로그로 유지해 병원 정보가 없는 기존 KB 검색에 섞이지 않도록 했다. 현재 팀 Agent에 가상 내규를 자동 주입하는 단계는 없다.

‘이번 주말 나이트에 책임 선생님 몇 분 잡아요?’ 같은 질문은 확인된 날짜별로
`rule_key="night_head_nurse_minimum"`을 조회한다. 이 조항의 적용 대상은 프로젝트의
`Night` 근무조와 `HeadNurse` 자격이다. 승인된 한시 공지는 `overrides`에 명시된 기본 조항에만
우선한다. 공개 전과 기간 종료 후에는 기본 조항을 사용한다. 두 한시 공지가 동시에 유효하면
확인을 요청한다. 가상 카탈로그를 읽을 때 구조화한 `minimum` 값이 조항 문장과 일치하는지 확인한다.

강의안 Lecture 6 슬라이드 73, 77, 90, 92의 문서 적격성·개정 추적과 Lecture 7 슬라이드 51–52, 66–67의 근거 검색·평가 레이블을 참고했다. 문항과 출처 레이블은 같은 작성자가 만든 검토용 파일럿이다.

## 재현

```bash
python -m unittest discover -s rag/tests
python -m rag.evaluate_v4 --output outputs/rag_v4_temporary_policy
python -m rag.evaluate_policy_coverage
```

질의별 후보, Recall, 필수 근거 완전 검색률, Context 문자 수, 부적격판 비율, 근거 없는 경우 미반환율을 CSV·JSON에 남긴다. [실험 결과](RESULTS_V4.md)

배치 검증 데모는 SciPy/HiGHS를 사용한다. 승인된 근거의 값을 테스트 코드가 기존 수요 변경 요청으로 전달한다.
