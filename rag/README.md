# rag/ — Modeling knowledge retrieval (IDO6005)

담당: RAG 담당. 이 패키지는 `agent/`가 Tool 또는 LCEL context로 사용하는 검색 부품이다. 최종 LLM 생성, Solver 실행, 근무표 검증은 담당 영역이 아니다.

## v3 요약 (2026-12-12)

기존 ID 28개를 포함해 52개 Chunk를 제공한다. 원본의 S1–S7, 프로젝트가 검증하는 제약, 선택 가능한 모델링 방법을 metadata와 실제 프롬프트에 표시한다. `retrieve_knowledge`에는 `request_interpretation` category가 추가되었다. 편의 함수 기본값은 Sparse, 질의당 k=10이다.

- [Agent 연동 및 데이터 계약](AGENT_INTEGRATION_V3.md)
- [문헌·출처와 경계 처리](LITERATURE_V3.md)
- [변경 전후 비교와 작업 로그](KNOWLEDGE_V3.md)
- [검색 성능과 Context 실험](RETRIEVAL_V3.md)

아래의 기존 사용 예와 v1·v2 실험 수치는 버전 비교를 위해 보존한다.

## 1. 구성

- `knowledge/optimization.json`: 수리최적화 모델링 지식 13개
- `knowledge/nurse_rostering.json`: INRC-II H1–H4, S1–S7, 이력 및 데이터 규격 17개
- `knowledge/nurse_rerostering.json`: 사건 반영, 과거 고정, 변경 최소화 및 정보 공개 14개
- `knowledge/request_interpretation.json`: 요청 해석과 정규화 규격 8개
- `retriever.py`: JSON 로드 → chunk 단위 인덱싱 → metadata 필터 → 검색 → context 구성
- `test_queries.json`, `evaluate.py`: 별도로 작성한 개발용 검색 질의 24개와 검색 평가
- `tests/test_retriever.py`: 단위 테스트

한 JSON 레코드가 하나의 structure-aware chunk다. ID, 적용 범위(`scope`), 출처·절 번호, 제약조건 유형, 설명 및 예시 수식이 함께 저장된다. 별도 PDF 파싱, 문자 수 단위 청킹 및 대형 DB 서버는 필요하지 않다. 현재 자료는 논문·팀 데이터 설명서 기반으로 사람이 검토할 수 있도록 구조화한 요약 및 독립적으로 작성한 모델링 예시이며, 실제 병원 규정이나 법률 문서가 아니다.

## 2. 실행

레포 최상위 폴더, Python 3.11 권장. 기본 sparse 방식은 Python 표준 라이브러리만 사용한다. 별도 API key가 없다.

```bash
python -m rag.retriever "승인된 병가로 근무를 못하게 되었어" --top-k 5 --mode rerostering
python -m unittest discover -s rag/tests -v
python -m rag.evaluate --k 5 --output outputs/rag_retrieval_dev.csv
```

### Dense / Hybrid 선택 기능

```bash
pip install -r rag/requirements-dense.txt
python -m rag.retriever "나이트 횟수를 직원 사이에서 비슷하게 맞추고 싶다" --method dense --top-k 5
python -m rag.evaluate --method dense --k 5 --output outputs/rag_dense_dev.csv
python -m rag.evaluate --method hybrid --k 5 --output outputs/rag_hybrid_dev.csv
```

Dense는 `intfloat/multilingual-e5-small` 사전학습 모델을 사용한다. 최초 실행 시 모델을 다운로드하므로 인터넷 접근과 설치 공간이 필요하다. E5 규약에 따라 passage/query 접두사를 붙이고, L2 정규화된 임베딩의 내적으로 정확한 cosine similarity를 계산한다. Hybrid는 sparse와 dense 순위를 RRF(rank constant 60)로 결합한다. Dense/Hybrid의 모델 다운로드 및 추론은 팀 Windows 환경에서 v1과 v2 모두 실행 확인되었다. v2 개발셋 비교는 §8을 참고한다. 실패 시 조용히 sparse로 전환하지 않는다.

코퍼스가 52개이므로 인메모리 exact vector search를 사용한다. Chroma·FAISS를 요구하지 않으며 벡터 파일은 git에 올리지 않는다. sparse는 word/character n-gram TF-IDF cosine, dense는 의미 임베딩이다. 첫 호출에서 인덱스를 만들고 프로세스 내 캐시한다. 지식 파일이 수정되면 프로세스를 재시작한다. 현재 모델명·라이브러리 범위는 초안이며, 최종 실험 전에 실행한 라이브러리 버전과 모델 리비전을 기록해야 한다.

## 3. 에이전트 담당자에게 제공할 인터페이스 (연동 제안, 팀 합의 전)

```python
from rag import retrieve_knowledge, format_context, get_core_rules

# 관찰된 실제 요구사항을 전달; 모드는 agent에서 결정
r = retrieve_knowledge(
    "승인된 병가가 발생했어",
    top_k=5,
    mode="rerostering",  # rostering / rerostering / both
    method="sparse",    # sparse / dense / hybrid
)
print(r["status"], [h["id"] for h in r["hits"]])
context = format_context(r, include_core=True)
# context와 observation을 LCEL prompt 또는 Tool result에 사용
```

`retrieve_knowledge(query, top_k=5, *, mode='both', category=None, method='sparse', min_score=None, model_name=...)`는 JSON 직렬화 가능한 dict를 반환한다.

- `status`: `candidates` 또는 `no_evidence`; 검색 후보의 존재 여부이지 근거 충분성 판정이 아니다.
- `hits`: ID, 제목, 분류, kind, 설명, 예시 수식, 출처, 절 번호, 순위, score.
- `retrieval_ms`: 인덱스 최초 구축 시간을 제외한 조회 시간.
- `category`: `optimization`, `nurse_rostering`, `nurse_rerostering`, `request_interpretation` 중 선택 가능.
- `min_score`: sparse/dense cosine 하한(선택); hybrid RRF에는 적용하지 않는다. 아직 근거 충분성을 구분할 임계값으로 보정하지 않았다.

복합 요청은 agent에서 요구사항을 분해해 각각 조회한 뒤 ID를 기준으로 중복 제거한다. 예를 들어 병가와 과거 고정을 별개 쿼리로 검색한다. `format_context`는 단일 결과 또는 `hits` 목록을 받고 출처와 함께 프롬프트용 문자열을 생성한다.

`get_core_rules(mode)`는 필수 기본 문맥을 항상 포함하기 위한 별도 함수다. H1–H4 등은 검색 순위에 따라 적용 여부를 결정하지 않는다. 필수 제약은 데이터 및 Solver/검증 코드에서도 독립적으로 강제해야 한다. `format_context(..., include_core=True)`의 core 포함 여부는 RAG ablation 실험에서 기록하고, 기본 hard 제약 검증은 모든 비교군에서 동일하게 유지한다. RAG 없는 비교군도 동일한 필수 운영 규칙을 실제 instance와 solver로부터 적용해야 한다.

## 4. 데이터 및 모델 계약

- 팀 데이터 v2.0: Early / Day / Late / Night + OFF, 자격별 coverage. Early와 Day를 합치지 않는다. 자격을 중복 계상하지 않는다.
- H1–H4는 hard, INRC-II S1–S7은 soft. `minimum`과 `target`은 다르다. 승인 병가는 hard이고 희망 휴무는 soft다.
- `x[i,d,s,k]`는 제안 표기이고 실제 solver 변수/API는 agent 담당자와 매핑해야 한다. `z[i,d,state]`는 OFF까지 포함한 one-hot 배정 상태(shift,skill)로 정의할 때 사용하는 예시다. 전체 S1–S7 비용의 정확한 경계 수식은 solver 구현에서 원본 명세를 대조해야 한다.
- 과거 배정은 근무조·자격을 모두 고정한다. 미래 사건이나 `data/evaluation/`, `load_expectations()` 결과는 검색 데이터에 사용하지 않는다.
- 본 RAG는 실제 ID, 날짜, 인원, 금지 전환의 수치나 실제 법적 휴식시간을 추측하지 않는다. 실제 값은 observation에서 취득하고 정보가 부족하면 확인한다.
- 모든 수정 결과는 `data.validate_roster` 등을 통해 검증한다. 잘못된 후보는 채택하지 않는다.

## 5. v1 검색 개발 검증

`python -m rag.evaluate --k 5`는 검색만 실행하고 생성·Solver 없이 평가한다. 자체 작성한 21개 지원 질문과 3개 근거 없는 질문을 사용한다. Hit@k, EvidenceRecall@k, MRR@k는 지원 질문에 대해서만 계산한다. 근거 없는 질문에 대한 `unsupported_no_candidate_rate`는 후보 0개 비율이며, 최종 답변의 올바른 보류율이 아니다. 근거가 없는 질문에도 유사한 자료가 반환될 수 있으므로 Agent 단계에서 근거 확인/보류가 필요하다.

v1 기준 로컬 검증: 단위 테스트 10/10 통과. Sparse 개발셋(k=5): Hit 90.48%, EvidenceRecall 88.10%, MRR 0.6278. 순위 실패 및 복합 근거 누락 사례가 있으며 미지원 질문 3개 중 2개에는 후보가 반환되었다. 이를 숨기지 않고 dense/hybrid 및 query 분해 효과를 별도로 확인한다. 개발자가 작성한 질의이므로 독립 benchmark나 전체 Agent 성공률로 해석하면 안 된다. 최종 평가 질문은 벤치마크 담당자가 독립 작성하는 것이 권장된다.

## 6. 출처와 재현성

- INRC-II 원본 규칙: Ceschia et al., *Second International Nurse Rostering Competition (INRC-II) — Problem Description and Rules*, §2.5 및 경계 처리, https://arxiv.org/abs/1501.04177 ; 팀 레포 `data/INRC2.pdf`.
- 팀 데이터 정의: `data/README.md`, `data/README_forjiho.md` (v2.0). 원본 INRC-II의 다단계 주차별 정보 공개와 팀의 28일 월초 전체 정보 편성을 구분한다.
- 재편성 참고: *The nurse rerostering problem: Strategies for reconstructing disrupted schedules*, Computers & Operations Research 104 (2019), 319–337, https://doi.org/10.1016/j.cor.2018.12.014 ; 초록의 재편성 및 horizon/soft relaxation 개념 참고, 수식은 프로젝트용 예시.
- 강의 연계: Lecture 6 (index/query lane, chunk metadata, context grounding), Lecture 7 (sparse/dense/hybrid, RRF, EvidenceRecall/MRR, 실패 분석).
- AI 지원: 이 초안의 구조화 지식, 검색 코드 및 테스트 질의는 ChatGPT 지원으로 작성하였다. 팀원이 출처와 수식을 검토하고 실제 사용된 방식과 자체 수정 부분을 최종 발표/README에 기록한다.

공통 `requirements.txt`, `.env.sample` 및 다른 담당자의 폴더는 수정하지 않았다. Dense 라이브러리를 최종 채택하면 팀 채팅에 알리고 공통 requirements에 반영한다. 실행 결과는 `outputs/`에 저장하고 git에 올리지 않는다.

## 7. v1 → v2 knowledge review (2026-12-12)

v1 baseline: 28 chunks, 24 developer-authored queries (21 supported, 3 unsupported). All 12 method/k combinations executed in the team's Windows environment. Hit and EvidenceRecall below are percentages, MRR unitless. These are **v1** results, not v2 results.

| Method | k | Hit | EvidenceRecall | MRR |
|---|---:|---:|---:|---:|
| Sparse | 1 | 47.62 | 40.48 | 0.4762 |
| Sparse | 3 | 71.43 | 66.67 | 0.5873 |
| Sparse | 5 | 90.48 | 88.10 | 0.6278 |
| Sparse | 10 | 95.24 | 92.86 | 0.6337 |
| Dense | 1 | 38.10 | 35.71 | 0.3810 |
| Dense | 3 | 76.19 | 71.43 | 0.5397 |
| Dense | 5 | 80.95 | 78.57 | 0.5516 |
| Dense | 10 | 100.00 | 95.24 | 0.5813 |
| Hybrid | 1 | 61.90 | 54.76 | 0.6190 |
| Hybrid | 3 | 71.43 | 64.29 | 0.6667 |
| Hybrid | 5 | 95.24 | 90.48 | 0.7238 |
| Hybrid | 10 | 100.00 | 97.62 | 0.7291 |

Initial integration candidate: explicitly call `retrieve_knowledge(query, top_k=10, mode=..., method="hybrid")`. This is provisional; the v2 corpus must be re-evaluated and independent evaluation is still needed. The public function defaults are unchanged for compatibility. Dense and hybrid executed successfully on the v1 Windows environment. The nonauthenticated Hugging Face warning did not prevent execution. Retrieval times exclude index creation; query-time measurements are noisy and not a measure of total agent latency.

### Knowledge edits

- Clarify the mapping between the assignment variable x and the one-hot roster state z, including OFF (OPT-01, OPT-05, NRRP-02).
- Clarify S2/S3 stretch length and boundary semantics, and add natural-language aliases. Source: INRC-II §2.5.1 and Appendix B. The exact final-horizon convention of the team's solver must still be checked.
- Clarify S5 only applies to contracts with the complete-weekend flag and the nonnegative penalty is minimized with positive weight.
- Distinguish keeping the last accepted roster as a record from certifying that roster as feasible under new requests (NRRP-06, OPT-07). No silent hard relaxation.
- H1–H4 and the base S1–S7 objective, if required by the team, must be implemented from the data/model contract, not selected or dropped by retrieval rank. RAG contributes modeling evidence and request-specific references; it is not a feasibility checker.

No retrieval algorithm, public API, question labels, or other team folder changed. Aliases and content were revised after inspecting the v1 development failures, so repeated results are development-set checks, not independent evidence of generalization. Separate RAG search quality from the agent's actual evidence sufficiency and task success. A nonempty hit list is not an approval or proof. For hybrid RRF, raw fused scores are not cosine probabilities; do not choose an abstention threshold without independent calibration.

v2 checks in the patch-generation environment: 10/10 unit tests passed; sparse k=5 Hit 95.24%, EvidenceRecall 95.24%, MRR 0.7690; sparse k=10 Hit/Recall 100% on the same development queries. Dense/hybrid on **v2** remain untested in that environment; rerun locally. All supported questions having a hit does not mean unsupported questions are correctly rejected.

Remaining: independent questions from benchmark teammate; verification of the precise S2/S3 solver boundary convention and all objective weights; agree method/k and interface with agent teammate; validate retrieved evidence is actually sufficient for each request, then verify output with the data/solver tools. No real hospital or legal rules were added.


## 8. v2 실행 검증 및 연동 제안 (2026-12-12)

팀 Windows 환경에서 v2 코퍼스로 6개 설정 실행 및 기존 10개 단위 테스트 통과를 확인했다. 같은 24개 개발 질의(21 supported, 3 unsupported)를 재사용했다. 지원 질의에 대한 Hit/Recall은 백분율이다.

| Method | k | Hit | EvidenceRecall | MRR | Mean retrieval ms | Unsupported no candidate |
|---|---:|---:|---:|---:|---:|---:|
| sparse | 5 | 95.24 | 95.24 | 0.7690 | 0.053 | 33.33% |
| sparse | 10 | 100.00 | 100.00 | 0.7743 | 0.055 | 33.33% |
| dense | 5 | 90.48 | 90.48 | 0.6230 | 9.994 | 0.00% |
| dense | 10 | 100.00 | 100.00 | 0.6366 | 10.288 | 0.00% |
| hybrid | 5 | 100.00 | 97.62 | 0.7238 | 10.687 | 0.00% |
| hybrid | 10 | 100.00 | 100.00 | 0.7238 | 9.197 | 0.00% |

- v2에서 k=10은 세 방식 모두 Hit/Recall 100%였다. Sparse는 이 중 MRR이 가장 높고 추가 임베딩 의존성이 없다. **잠정 통합 기본값은 sparse, k=10**으로 제안한다. Hybrid k=5는 더 적은 후보로 Recall 97.62%를 확보하는 대안이다. 독립 질의 및 전체 Agent 성능으로 최종 결정한다.
- 이전 v1 측정은 그대로 보존한다. 위 결과는 실패 사례를 보고 지식을 수정한 개발셋 결과이며 독립 검증이나 전체 Agent 성능이 아니다.
- 미지원 질의 3개 중 Sparse는 2개, Dense/Hybrid는 3개 모두 후보를 반환했다. 이는 오답률이 아니다. 현재 RAG는 근거 충분성 자동 판정을 하지 않는다. 별도 보류/추가 확인 및 검증은 Agent의 책임이다.
- 검색 시간은 인덱스 초기 구축과 LLM/Solver 시간을 제외한다. 전체 지식이 28개이므로 동일 코어를 사용하는 full-context(no retrieval) 비교군도 유용할 수 있다. 코어와 검색 결과의 중복을 제거한 실제 context 길이를 기록한다.

### 통합용 편의 함수 (v2 handoff)

```python
from rag import build_modeling_context

result = build_modeling_context(
    ["승인 병가로 근무 불가", "기존 근무표 변경 최소화"],
    mode="rerostering",
    method="sparse",  # hybrid / dense도 선택 가능
    top_k=10,
)
context = result["context"]
# context와 실제 observation을 LLM에 전달하여 근거 확인 및 모델링
# result["traces"], result["context_ids"]는 로그/평가에 기록
```

- 단일 문자열 또는 실제 공개된 요청을 분리한 문자열 목록을 받는다. LLM 기반 질의 분해는 내부에서 수행하지 않는다.
- `top_k`는 쿼리당 후보 개수이고 코어 포함 최종 문서 수와 다르다. 동일 ID는 context에서 한 번만 표시한다. 여러 질의에서는 context 길이가 늘 수 있다.
- `core_ids`, `retrieved_ids`, `context_ids`, `traces`, `missing_queries`를 분리한다. 순위/score는 개별 질의 trace에 보존한다.
- `evidence_sufficiency`는 항상 `not_assessed`이다. `status=candidates`는 실행 승인이나 정답 여부가 아니다. `missing_queries`가 비어 있어도 근거 검증이 필요하다. 근거 부족 또는 불명확한 실제 값은 추가 확인/blocked 처리한다.
- 기존 `retrieve_knowledge`, `get_core_rules`, `format_context`는 변경하지 않았다. 별도 패키지 추가 없이 기본 sparse 통합 기능이 작동한다. Dense/Hybrid는 기존 선택 의존성을 사용하며 설치/모델 오류를 숨기지 않는다.
- 새 편의 함수의 단일·복합 질의, 중복 제거, 빈 후보, 모드/입력 검증을 추가 테스트했다. 패치 생성 환경에서 전체 14개 단위 테스트 통과. 실제 Agent 및 Dense/Hybrid를 이용한 편의 함수 통합 실행은 팀 환경에서 아직 검증하지 않았다.

최종 결정 필요: Agent 담당자의 함수 채택 여부, 기본 지식/목적함수의 동일 조건 적용, 독립 테스트 질의, 근거 충분성·실제 제약 준수 검증. 팀 데이터·솔버·Agent 파일과 공통 requirements는 수정하지 않았다.
