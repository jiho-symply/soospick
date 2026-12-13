# inrc2_50n_28d 모델링 답지

이 문서는 공통 수식에 이 인스턴스의 실제 값을 연결한 답지입니다. 최적 스케줄은 아직 계산하지 않았습니다.

- 공통 수식: [FORMULATION.md](../../modeling/FORMULATION.md)
- 전체 파라미터와 요청별 연결: [model.json](model.json)
- 모델 해시와 검증 상태: [manifest.json](manifest.json)

| 항목 | 값 |
|---|---|
| 기간 | 2027-02-01 ~ 2027-02-28 |
| 간호사 / 날짜 / 근무조 / 자격 | 50 / 28 / 4 / 4 |
| 전개한 정수 변수 / 선형 제약 | 41934 / 59223 |

## 선택된 구성요소

LINK, H1, H2, H3, H4, S1, S2_SHIFT, S2_WORK, S3, S4, S5, S6, S7

## 목적함수 가중치

| 구성요소 | 가중치 |
|---|---:|
| S1 | 30 |
| S2_SHIFT | 15 |
| S2_WORK | 30 |
| S3 | 30 |
| S4 | 10 |
| S5 | 30 |
| S6 | 20 |
| S7 | 30 |

## 월초 요청 → 수식

아래 날짜와 근무조는 자연어 표현이 아닌 정규화된 정답 값입니다. 모든 요청은 model.json에 포함됩니다.

| 요청 | 종류 | 대상 | 날짜 | 근무조 | 모델링 |
|---|---|---|---|---|---|
| R000 | planning_instruction | 병동 전체 | 전체 기간 | 전체 근무조 | LINK, H1, H2, H3, H4, S1, S2_SHIFT, S2_WORK, S3, S4, S5, S6, S7 |
| R001 | preference | NU_7 | 2027-02-02 | Early, Day, Late, Night | S4 |
| R002 | preference | TR_42 | 2027-02-02 | Early, Day, Late, Night | S4 |
| R003 | preference | HN_4 | 2027-02-04 | Early, Day, Late, Night | S4 |
| R004 | preference | NU_16 | 2027-02-04 | Early, Day, Late, Night | S4 |
| R005 | preference | NU_23 | 2027-02-04 | Late | S4 |
| R006 | preference | HN_5 | 2027-02-05 | Early | S4 |
| R007 | preference | TR_42 | 2027-02-05 | Late | S4 |
| R008 | preference | CT_32 | 2027-02-06 | Early, Day, Late, Night | S4 |
| R009 | preference | NU_26 | 2027-02-09 | Early, Day, Late, Night | S4 |
| R010 | preference | CT_31 | 2027-02-10 | Late | S4 |
| R011 | preference | NU_7 | 2027-02-10 | Early, Day, Late, Night | S4 |
| R012 | preference | TR_43 | 2027-02-10 | Day | S4 |
| R013 | preference | CT_35 | 2027-02-11 | Early, Day, Late, Night | S4 |
| R014 | preference | HN_4 | 2027-02-11 | Early, Day, Late, Night | S4 |
| R015 | preference | NU_11 | 2027-02-11 | Day | S4 |
| R016 | preference | NU_22 | 2027-02-11 | Day | S4 |
| R017 | preference | TR_46 | 2027-02-11 | Night | S4 |
| R018 | preference | HN_5 | 2027-02-12 | Early, Day, Late, Night | S4 |
| R019 | preference | NU_20 | 2027-02-12 | Early, Day, Late, Night | S4 |
| R020 | preference | NU_26 | 2027-02-12 | Early, Day, Late, Night | S4 |
| R021 | preference | CT_31 | 2027-02-13 | Early, Day, Late, Night | S4 |
| R022 | preference | NU_8 | 2027-02-13 | Late | S4 |
| R023 | preference | NU_8 | 2027-02-13 | Night | S4 |
| R024 | preference | TR_41 | 2027-02-13 | Day | S4 |
| R025 | preference | CT_28 | 2027-02-14 | Early, Day, Late, Night | S4 |
| R026 | preference | CT_30 | 2027-02-14 | Early | S4 |
| R027 | preference | CT_39 | 2027-02-14 | Early, Day, Late, Night | S4 |
| R028 | preference | NU_8 | 2027-02-14 | Late | S4 |
| R029 | preference | NU_21 | 2027-02-15 | Late | S4 |
| R030 | preference | CT_33 | 2027-02-16 | Early, Day, Late, Night | S4 |
| R031 | preference | TR_42 | 2027-02-16 | Early, Day, Late, Night | S4 |
| R032 | preference | CT_31 | 2027-02-17 | Early, Day, Late, Night | S4 |
| R033 | preference | NU_24 | 2027-02-17 | Early, Day, Late, Night | S4 |
| R034 | preference | NU_10 | 2027-02-20 | Early, Day, Late, Night | S4 |
| R035 | preference | NU_22 | 2027-02-21 | Late | S4 |
| R036 | preference | HN_4 | 2027-02-22 | Night | S4 |
| R037 | preference | NU_16 | 2027-02-22 | Early, Day, Late, Night | S4 |
| R038 | preference | TR_41 | 2027-02-22 | Night | S4 |
| R039 | preference | TR_42 | 2027-02-22 | Early | S4 |
| R040 | preference | CT_38 | 2027-02-23 | Night | S4 |
| R041 | preference | NU_10 | 2027-02-23 | Day | S4 |
| R042 | preference | NU_16 | 2027-02-23 | Early, Day, Late, Night | S4 |
| R043 | preference | NU_22 | 2027-02-23 | Night | S4 |
| R044 | preference | NU_23 | 2027-02-23 | Late | S4 |
| R045 | preference | NU_9 | 2027-02-23 | Late | S4 |
| R046 | preference | TR_40 | 2027-02-23 | Late | S4 |
| R047 | preference | TR_44 | 2027-02-23 | Early, Day, Late, Night | S4 |
| R048 | preference | TR_48 | 2027-02-23 | Early, Day, Late, Night | S4 |
| R049 | preference | CT_28 | 2027-02-24 | Day | S4 |
| R050 | preference | HN_2 | 2027-02-24 | Early, Day, Late, Night | S4 |
| R051 | preference | NU_16 | 2027-02-24 | Early, Day, Late, Night | S4 |
| R052 | preference | NU_6 | 2027-02-24 | Late | S4 |
| R053 | preference | TR_43 | 2027-02-24 | Early, Day, Late, Night | S4 |
| R054 | preference | CT_38 | 2027-02-25 | Early, Day, Late, Night | S4 |
| R055 | preference | HN_2 | 2027-02-25 | Night | S4 |
| R056 | preference | HN_5 | 2027-02-25 | Early, Day, Late, Night | S4 |
| R057 | preference | NU_11 | 2027-02-25 | Early, Day, Late, Night | S4 |
| R058 | preference | NU_22 | 2027-02-25 | Late | S4 |
| R059 | preference | NU_9 | 2027-02-25 | Late | S4 |
| R060 | preference | TR_46 | 2027-02-25 | Day | S4 |
| R061 | preference | CT_30 | 2027-02-26 | Day | S4 |
| R062 | preference | CT_36 | 2027-02-26 | Early, Day, Late, Night | S4 |
| R063 | preference | HN_4 | 2027-02-26 | Early, Day, Late, Night | S4 |
| R064 | preference | NU_11 | 2027-02-26 | Early, Day, Late, Night | S4 |
| R065 | preference | NU_18 | 2027-02-26 | Early, Day, Late, Night | S4 |
| R066 | preference | NU_9 | 2027-02-26 | Early, Day, Late, Night | S4 |
| R067 | preference | TR_47 | 2027-02-26 | Night | S4 |
| R068 | preference | TR_48 | 2027-02-26 | Early, Day, Late, Night | S4 |
| R069 | preference | CT_37 | 2027-02-27 | Night | S4 |
| R070 | preference | NU_11 | 2027-02-27 | Night | S4 |
| R071 | preference | NU_14 | 2027-02-27 | Day | S4 |
| R072 | preference | NU_21 | 2027-02-27 | Early, Day, Late, Night | S4 |
| R073 | preference | NU_25 | 2027-02-27 | Day | S4 |
| R074 | preference | NU_7 | 2027-02-27 | Early, Day, Late, Night | S4 |
| R075 | preference | TR_41 | 2027-02-27 | Early, Day, Late, Night | S4 |
| R076 | preference | TR_44 | 2027-02-27 | Late | S4 |
| R077 | preference | CT_28 | 2027-02-28 | Late | S4 |
| R078 | preference | HN_3 | 2027-02-28 | Early, Day, Late, Night | S4 |
| R079 | preference | NU_10 | 2027-02-28 | Early, Day, Late, Night | S4 |
| R080 | preference | NU_16 | 2027-02-28 | Early | S4 |
| R081 | preference | NU_25 | 2027-02-28 | Day | S4 |

S4의 각 행은 `10 × Σ y[해당 간호사, 해당 날짜, 요청한 근무조]` 목적항입니다.
H1~H4 및 S1~S7의 계약·수요·이력 조건도 함께 포함됩니다. 자연어에 반복해서 쓰지 않아도 기본 조건을 생략하지 않습니다.

## 실제 수식 적용 예

요청 `R001`는 다음 목적항을 추가합니다. 변수 이름의 날짜는 절대 날짜입니다.

```text
10 * y|NU_7|2027-02-02|Early + 10 * y|NU_7|2027-02-02|Day + 10 * y|NU_7|2027-02-02|Late + 10 * y|NU_7|2027-02-02|Night
```

최소 인원(H2)의 한 행:

```text
x[HN_0,2027-02-01,Early,Nurse] + x[HN_1,2027-02-01,Early,Nurse] + x[HN_2,2027-02-01,Early,Nurse] + x[HN_3,2027-02-01,Early,Nurse] + x[HN_4,2027-02-01,Early,Nurse] + x[HN_5,2027-02-01,Early,Nurse] + x[NU_6,2027-02-01,Early,Nurse] + x[NU_7,2027-02-01,Early,Nurse] + x[NU_8,2027-02-01,Early,Nurse] + x[NU_9,2027-02-01,Early,Nurse] + x[NU_10,2027-02-01,Early,Nurse] + x[NU_11,2027-02-01,Early,Nurse] + x[NU_12,2027-02-01,Early,Nurse] + x[NU_13,2027-02-01,Early,Nurse] + x[NU_14,2027-02-01,Early,Nurse] + x[NU_15,2027-02-01,Early,Nurse] + x[NU_16,2027-02-01,Early,Nurse] + x[NU_17,2027-02-01,Early,Nurse] + x[NU_18,2027-02-01,Early,Nurse] + x[NU_19,2027-02-01,Early,Nurse] + x[NU_20,2027-02-01,Early,Nurse] + x[NU_21,2027-02-01,Early,Nurse] + x[NU_22,2027-02-01,Early,Nurse] + x[NU_23,2027-02-01,Early,Nurse] + x[NU_24,2027-02-01,Early,Nurse] + x[NU_25,2027-02-01,Early,Nurse] + x[NU_26,2027-02-01,Early,Nurse] + x[NU_27,2027-02-01,Early,Nurse] >= 1
```
