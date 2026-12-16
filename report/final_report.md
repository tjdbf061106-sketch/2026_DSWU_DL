# 류마티스 관절염 JAK1 억제 후보 가상 스크리닝 최종 보고서

---

## 1. 한 줄 요약과 최종 후보

ChEMBL 제공 290만 개 화합물에서 시작했습니다. 류마티스 관절염 중등도–중증 활동성(csDMARD 불충분 반응) 환자군을 대상으로 JAK1 억제 후보를 찾는 것이 목표입니다. 리간드 기반 예측과 ADMET 경고를 거친 뒤 **최종 후보 2,000개**를 확정했습니다. 이 중 236개(11.8%)는 이미 학습에 쓴 화합물이고 81%는 모델 적용 범위 밖입니다. 이 순위표는 결과가 아니라 가설이며, 도킹은 이 가설을 물리로 검증하는 단계로, 아직 실행되지 않았습니다.

근거: `experiment/screening_full/full_library_summary.json`, `experiment/screening_full/selectivity_summary.json`, `experiment/screening_full/admet_summary.json`, `experiment/screening_full/applicability_summary.json`.

## 2. 질병·하위유형·타겟·안티타겟·PDB 구조 선정 근거

질병은 류마티스 관절염(MONDO_0008383)입니다. 하위유형은 혈청형이 아니라 치료 단계로 정의했습니다. ACPA 양성/음성 하위유형 어느 쪽에도 JAK1이 연관 근거로 잡히지 않기 때문입니다. 대신 승인된 JAK 억제제가 실제 적응증을 갖는 환자군, 즉 메토트렉세이트 등 csDMARD에 불충분 반응한 중등도–중증 활동성 환자로 정의했습니다.

타겟은 JAK1입니다. JAK1은 RA 연관 점수 0.719(임상 근거 0.993), 중복 제거 후 고유 화합물 10,256개, Murcko 골격 3,864종, assay 583개로 후보였던 TYK2(5,920개)보다 학습 데이터가 약 1.7배 많습니다. 조절 방향은 억제입니다. ChEMBL mechanism 17건 전부가 INHIBITOR입니다.

안티타겟은 JAK2로 잡았습니다. JAK2 억제가 EPO·TPO 신호를 함께 막아 빈혈·혈소판감소 위험으로 이어지기 때문입니다. JAK1과 JAK2를 모두 측정한 화합물은 8,278개로, JAK1 집합의 80.7%, JAK2 집합의 66.3%입니다. TYK2를 안티타겟으로 쓰면 공통 화합물이 3,288개에 그칩니다.

PDB 구조는 6N7A를 골랐습니다. X-ray 1.33 Å, 변이 없음, JH1 키나아제 도메인(잔기 854–1154), 약물 크기 리간드 KEV가 단 하나입니다. 리간드가 하나뿐이라 탐색 상자 기준이 모호하지 않습니다. 백업 구조는 6N77입니다.

근거: `docs/target_selection.md`, `experiment/target_audit/target_candidates.csv`, `experiment/target_audit/target_comparison_JAK1_vs_JAK2.csv`, `experiment/target_audit/target_comparison_TYK2_vs_JAK1.csv`, `experiment/target_audit/target_comparison_JAK1_vs_JAK2_overlap.json`, `experiment/chembl_activity_count_audit.csv`, `experiment/rcsb_top5_structure_audit.csv`, `experiment/target_audit/JAK1_receptor_candidates.csv`, `experiment/target_audit/provenance.json`, `experiment/target_audit/JAK1_receptor_provenance.json`.

## 3. 계산 자원 제약과 모델 선택

이 PC의 실측값은 CPU 8논리코어/4물리코어, RAM 7.72GB, CUDA 없음, Docker 없음입니다.

이런 환경에서 예측 모델 전략은 단순합니다. 활성 모델은 학습이 빠르고 CPU에서 의미 있는 성능 차이가 나는 구조를 쓰되, JAK1과 JAK2의 선택성을 같은 방식으로 내야 하므로 두 타겟에 같은 아키텍처를 썼습니다. JAK1에서는 메시지 전달 GNN과 지문 MLP를 모두 학습했고 GNN이 근소하게 나았습니다. JAK2는 GNN을 학습하지 않았고 지문 MLP만 썼습니다.

ADMET은 학습이 아니라 예측이므로 실행 환경을 분리했습니다. ADMET-AI는 torch 2.5/numpy 1.26을 고정하므로 학습 환경(torch 2.14.1)과 섞지 않았습니다. 별도 `.venv-admet`에서 실행했습니다.

도킹은 Docker 대신 GNINA 릴리스 바이너리를 Colab GPU에서 돌리는 경로로 잡았습니다. 이 PC에서는 CUDA가 없으므로 로컬 도킹을 하지 않았습니다.

주의: 아래 두 벤치마크는 이 PC가 아니라 다른 PC에서 측정한 값입니다. 이 PC 실측과 섞어 쓰지 않습니다.

- ADMET-AI 5코어 처리량: CPU 5코어에서 10,000개 예측에 470.95초, 초당 약 21.2개. 전체 290만 개 단순 추정치는 약 37.9시간.
- GNINA 단일 리간드: CPU 5코어에서 1개 리간드에 2.67초.

근거: `experiment/run_environment.json`, `experiment/benchmark_admet_5core_metadata.json`, `docs/benchmark_admet_5core.md`, `experiment/benchmark_gnina_5core_metadata.json`, `docs/benchmark_gnina_5core.md`, `experiment/figures/model_cost.png`.

![모델 비용 대비 성능](../experiment/figures/model_cost.png)

## 4. 라이브러리 전처리와 스크리닝

오염을 막기 위해 입력 출처를 SHA-256으로 기록했습니다. ChEMBL 제공 파일 `chembl_37_id_smiles.zip`이며, 해시값은 `fc7552122ff73bde8e7483ade70959aaede2b8c9e7998c4585812f2309d82416`입니다.

전체 290만 개 스크리닝 결과는 다음과 같습니다. 병렬 16샤드, 총 1,274.8초, 초당 약 2,310개입니다.

| 단계 | 남은 수 | 근거 |
|---|---:|---|
| 입력 | 2,897,819 | `experiment/inputs_manifest.csv` |
| SMILES 오류 | 15 | `experiment/screening_full/full_library_summary.json` |
| Ro5 통과 | 2,502,039 | `experiment/screening_full/full_library_summary.json` |
| Ro5 탈락 | 395,765 | `experiment/screening_full/full_library_summary.json` |
| 고유 Murcko 골격 | 781,760 | `experiment/screening_full/full_library_summary.json` |
| 대표 화합물 | 1,050,446 | `experiment/screening_full/full_library_summary.json` |

수지 검산은 입력 = 오류 + Ro5 탈락 + Ro5 통과가 16샤드 각각과 합계에서 모두 일치합니다. 재시작 안전성도 확인했습니다. 중단 후 재실행 0.98초, 산출 파일 SHA-256 동일.

먼저 512개 표본으로 파이프라인을 검산했습니다. Ro5 후 453개 통과, 골격 대표 후 449개였습니다.

근거: `experiment/inputs_manifest.csv`, `experiment/filtering_summary.csv`, `experiment/screening/counts.json`, `experiment/screening/audit.csv`, `experiment/screening/representatives.csv`, `experiment/screening_full/full_library_summary.json`.

![단계별 후보 수 변화](../experiment/figures/screening_funnel.png)

물성 분포는 Ro5를 통과한 라이브러리가 어떤 범위에 모여 있는지 보여줍니다.

![물성 분포](../experiment/figures/property_distributions.png)

## 5. 사용한 모델별 입력·출력·검증 분할·성능·역할

### 5.1 용해도 회귀

교육용 기준 모델로 ESOL MLP를 학습했습니다. Scaffold 분리, test MAE 0.700, R² 0.846입니다. 사냥 대상이 아니라 파이프라인 시연용입니다. logS 임계값 -4.0으로 449개 중 124개가 통과했습니다.

근거: `experiment/screening/solubility_metrics.json`, `experiment/screening/solubility.csv`.

### 5.2 JAK1 활성 모델

학습 데이터는 ChEMBL에서 엄격한 필터(IC50/Ki/Kd, relation '=', 단위 nM, pChEMBL 존재, 유효성 주석 없음)로 모았습니다. 원시 레코드 14,601개, 고유 화합물 10,256개, assay 583개입니다. pChEMBL 중앙값은 8.02입니다.

분할은 Bemis-Murcko 골격 단위입니다. fold = sha256(scaffold) % 10, test=fold 0, valid=fold 1, train=fold 2 이상. JAK1과 JAK2의 공통 화합물이 같은 fold로 가도록 공유를 걸었고, 분할 간 겹침은 0입니다.

두 구조를 학습했습니다. 지문 MLP는 test RMSE 0.6608, MAE 0.4887, R² 0.7341, 피어슨 0.8607, 61.5초. GNN은 test RMSE 0.6583, MAE 0.4924, R² 0.7361, 피어슨 0.8584, 547.7초. 최종 선택은 GNN입니다. 예측값은 모델 추정값이며 측정 결합력이나 임상 효능이 아닙니다.

재현성을 실측했습니다. 같은 설정으로 두 번 학습해 예측 파일이 바이트 단위로 동일했습니다.

근거: `experiment/activity_data/JAK1_activities.csv`, `experiment/activity_data/JAK1_summary.json`, `experiment/activity_model/JAK1_model_summary.json`.

### 5.3 JAK2 활성 모델

JAK2는 같은 필터로 원시 레코드 17,783개, 고유 화합물 12,478개, assay 861개입니다. pChEMBL 중앙값은 7.36입니다. 분할은 JAK1과 같은 골격 단위 규칙이며, JAK1·JAK2 공통 화합물이 같은 fold로 가도록 공유했습니다.

지문 MLP만 학습했습니다. test RMSE 0.7396, MAE 0.5555, R² 0.5371, 피어슨 0.7514, 46.8초. 예측값은 모델 추정값입니다.

근거: `experiment/activity_data/JAK2_activities.csv`, `experiment/activity_data/JAK2_summary.json`, `experiment/activity_model/JAK2_model_summary.json`.

### 5.4 활성 예측 대 실측

JAK1 테스트셋에서 예측과 실측의 관계는 아래와 같습니다. 예측이 실측을 어느 정도 따라가지만, 동일 선상에 있지는 않습니다.

![활성 모델 예측 대 실측](../experiment/figures/activity_parity.png)

근거: `experiment/activity_model/JAK1_test_predictions.csv`, `experiment/figures/activity_parity.png`.

### 5.5 선택성 점수와 후보 확정

선택성 점수는 예측 JAK1 pChEMBL − 예측 JAK2 pChEMBL입니다. 두 값을 뺐기 때문에 두 예측의 오차가 함께 커집니다. 실제로 개별 활성은 JAK1 r=0.855, JAK2 r=0.865인데 선택성은 r=0.505로 떨어집니다.

105만 개 대표를 채점하는 데 315.7초, 초당 약 3,327개입니다. 예측 JAK1이 7.0 이상인 화합물만 남기고, 그중 선택성이 높은 순으로 2,000개를 확정했습니다. 선별된 후보의 예측 선택성은 1.62에서 3.82 사이입니다. 평균 예측 JAK1은 5.14, 평균 선택성은 -0.17입니다.

근거: `experiment/screening_full/selectivity_summary.json`, `experiment/screening_full/selectivity_shortlist.csv`, `experiment/figures/selectivity_distribution.png`.

![선택성 분포](../experiment/figures/selectivity_distribution.png)

## 6. ADMET 기준값 보정

처음에는 분류 지표에 0.5를 넘으면 경고로 잡았습니다. 결과는 후보 2,000개 중 경고 0개가 2개뿐이었습니다. DILI 91.3%, hERG 85.2%, CYP3A4 저해 73.7%, BBB 71.7%가 걸렸습니다. 이 정도면 후보가 나쁜 게 아니라 기준이 틀렸다고 봐야 합니다.

답을 아는 화합물, 즉 이미 시판 중인 JAK 억제제로 같은 규칙을 검증했습니다. ChEMBL mechanism에서 JAK1 억제제로 등록된 화합물 15종(phase 4 9종 포함)을 같은 방식으로 예측했습니다.

| 지표 | 후보 2,000개 | 승인 약물 15종 | 근거 |
|---|---:|---:|---|
| DILI | 91.3% | 93.3% | `experiment/screening_full/admet_summary.json`, `experiment/screening_full/admet_reference/admet_summary.json` |
| BBB | 71.7% | 73.3% | 위 동일 |
| hERG | 85.2% | 66.7% | 위 동일 |
| ClinTox | 42.1% | 46.7% | 위 동일 |

경고 0개인 승인 약물이 하나도 없었습니다. 이 기준은 후보를 거르는 게 아니라 JAK 억제제 계열 전체를 거르고 있었습니다.

원인은 분류 모델 출력이 학습 데이터 클래스 비율을 따르기 때문입니다. hERG와 DILI는 원래 차단제·간손상 사례가 많이 실려 있어 출력이 높은 쪽으로 쏠립니다. 0.5가 "절반"을 뜻하지 않습니다. 실제로 공결정 리간드 KEV의 BBB_Martins 예측은 0.718로, 승인 약물 분포에서 정확히 47.9백분위입니다. 0.5 기준이면 경고지만 참조 분포에서는 중간입니다. ADMET-AI에는 DrugBank 승인 약물 참조 데이터가 기본 탑재돼 백분위를 함께 돌려주는데, 처음에 `drugbank_path=None`으로 그 기능을 꺼놓고 있었습니다.

고친 기준은 **승인 약물의 90%보다 나쁘면 경고**입니다. 같은 승인 약물 15종으로 검증하면, 0.5 기준에서는 경고 0개 0종, 2개 이하 4종이었는데 백분위 기준에서는 경고 0개 6종, 2개 이하 14종, BBB 경고 0%입니다.

보정 뒤에야 경고가 구별력을 가집니다. 후보와 승인 약물의 차이가 곧 신호입니다.

| 지표 | 후보 | 승인 약물 | 해석 | 근거 |
|---|---:|---:|---|---|
| CYP3A4_Veith | 45.6% | 13.3% | 후보의 실제 약점 | `experiment/screening_full/admet_summary.json`, `experiment/screening_full/admet_reference/admet_summary.json` |
| DILI | 31.4% | 13.3% | 후보의 실제 약점 | 위 동일 |
| Solubility_AqSolDB | 15.8% | 0.0% | 후보의 실제 약점 | 위 동일 |
| AMES | 10.9% | 0.0% | 후보의 실제 약점 | 위 동일 |
| hERG | 18.6% | 20.0% | 계열 특성 — 차이 없음 | 위 동일 |
| ClinTox | 39.3% | 46.7% | 계열 특성 — 후보가 오히려 나음 | 위 동일 |
| BBB_Martins | 0.1% | 0.0% | 문제 없음 | 위 동일 |

보정 후 후보 2,000개 중 경고 0개 277개, 경고 2개 이하 1,558개입니다. 실행은 ADMET-AI 1.4.0, 별도 `.venv-admet` 환경, 98개 열(지표 49 + 승인약물 백분위 49), 예측 76.5초입니다.

hERG와 ClinTox는 후보 선별에 쓸 수 없습니다. 승인된 JAK 억제제가 후보만큼, 혹은 더 많이 걸리기 때문입니다. 계열 특성이지 후보의 결함이 아닙니다.

근거: `docs/admet_calibration.md`, `experiment/screening_full/admet_predictions.csv`, `experiment/screening_full/admet_summary.json`, `experiment/screening_full/approved_jak1_drugs.csv`, `experiment/screening_full/admet_reference/admet_summary.json`, `experiment/figures/admet_flags.png`.

![후보 대 승인 약물 ADMET 경고율](../experiment/figures/admet_flags.png)

## 7. 순위표 신뢰도 점검

### 7.1 적용 범위 — 후보의 81%는 모델 학습 범위 밖

활성 모델은 JAK1 활성이 이미 측정된 화합물만 보고 학습했습니다. 처음 보는 화합물에 대해서도 숫자는 나오지만, 그 숫자가 보간인지 외삽인지 구분해주지 않습니다. 표준 방법으로 쟀습니다. 모델이 실제로 쓰는 Morgan 지문(radius 2, 2048 bit) 위에서 학습 화합물과의 최근접 Tanimoto 유사도를 계산했습니다.

| 구간 | 개수 | 중앙 유사도 | 외삽(<0.40) | 근거 |
|---|---:|---:|---:|---|
| 상위 100위 | 100 | 0.276 | 75.0% | `experiment/screening_full/applicability_summary.json` |
| 상위 500위 | 500 | 0.268 | 78.0% | 위 동일 |
| 후보 전체 | 2,000 | 0.268 | 81.0% | 위 동일 |
| ADMET 경고 0개 | 277 | 0.255 | 79.1% | 위 동일 |

기준점으로 승인 JAK 억제제 15종을 같은 방법으로 쟀습니다. 승인 약물은 중앙 유사도 1.000, 외삽 6.7%입니다. 이것이 "모델이 아는 화합물"의 모습이고, 우리 후보는 거기서 한참 떨어져 있습니다. 상위권이라고 더 가깝지도 않습니다. 상위 100위 75% 대 전체 81%입니다. 모델이 학습 화합물과 닮은 것을 위로 올리는 게 아니라는 뜻이라 단순 암기는 아니라는 신호이기도 하지만, 순위표를 결과가 아니라 가설로 다뤄야 한다는 결론은 그대로입니다.

근거: `experiment/screening_full/applicability_summary.json`, `experiment/figures/applicability_domain.png`, `experiment/figures/model_applicability.png`.

![학습 범위와의 거리](../experiment/figures/applicability_domain.png)

![라이브러리 예측 분포](../experiment/figures/model_applicability.png)

### 7.2 학습 화합물 혼입 — 11.8%는 이미 배운 것

ChEMBL 전체를 스크리닝했는데 학습 라벨도 거기서 나왔으니 당연한 결과입니다.

| 구분 | 개수 | 근거 |
|---|---:|---|
| JAK1 학습 집합에 있던 것 | 209 | `experiment/screening_full/applicability_summary.json` |
| JAK2 학습 집합에 있던 것 | 202 | 위 동일 |
| 둘 중 하나라도 본 것 | 236 (11.8%) | 위 동일 |
| 상위 100위 중 | 20 | 위 동일 |
| 상위 10위 중 | 3 | 위 동일 |

이 236개의 높은 점수는 예측이 아니라 암기입니다. 신규 후보와 섞어서 "발굴했다"고 말하면 안 됩니다. `final_candidates.csv`의 `in_training` 열로 구분해 두었습니다. 다만 이 화합물들은 JAK1·JAK2 실측값이 있으니 절차 검증에 쓸 수 있습니다.

근거: `experiment/screening_full/applicability_summary.json`, `experiment/screening_full/final_candidates.csv`(열 `in_training`).

### 7.3 절차 검증 — 절차는 끊김 없이 동작하나 일반화는 아님

양쪽 실측값이 있는 175개로 순위 매기는 절차 전체가 제대로 동작하는지 확인했습니다.

| 항목 | 값 | 근거 |
|---|---|---|
| 실제 JAK1 선택적(실측 > 0) | 174/175 (99.4%) | `experiment/screening_full/applicability_summary.json` |
| 실측 선택성 10배 이상 | 172/175 (98.3%) | 위 동일 |
| 예측 선택성 ↔ 실측 선택성 상관 | r = 0.505 | 위 동일 |
| 선택성 MAE | 0.343 | 위 동일 |

이건 독립적인 검증이 아닙니다. 모델이 이 화합물들의 라벨을 봤기 때문입니다. 지문 생성 → 모델 → 차감 → 정렬로 이어지는 절차가 끊긴 데 없이 동작한다는 것까지만 말해줍니다. 그래도 한 가지는 새로 알려줍니다. 선택성 점수는 개별 활성 예측보다 본질적으로 noisy하고, 보고서에서 그렇게 다뤄야 합니다.

### 7.4 구조 타당성 — 상위 100위의 14%가 키나아제 억제제로 보기 어려움

6~10위를 차지한 다섯 개가 전부 같은 분자의 입체이성질체였습니다. 이황화 결합을 가진 고리형 뎁시펩타이드입니다. ATP 경쟁적 키나아제 억제제의 모습이 아닙니다. Morgan 지문은 기본적으로 입체화학을 무시하므로 다섯 이성질체가 같은 예측값을 받았습니다. 후보 2,000개 중 174개가 이렇게 다른 화합물과 예측값이 완전히 겹칩니다.

키나아제 억제제답지 않은 구조(아마이드 4개 이상 / 12원 이상 거대고리 / 방향족 고리 없음)의 비율입니다.

| 구간 | 의심 비율 | 근거 |
|---|---:|---|
| 승인 JAK 억제제 15종 | 6.7% | `experiment/screening_full/applicability_summary.json` |
| 후보 상위 100위 | 14.0% | 위 동일 |
| 후보 상위 500위 | 5.8% | 위 동일 |
| 후보 2,000개 전체 | 4.8% | 위 동일 |

상위권에 몰려 있습니다. 모델이 학습 분포에서 먼 분자에 높은 점수를 주는 외삽 오류가 순위표 맨 위에서 나타나고 있습니다.

## 8. 도킹

도킹은 리간드 기반 모델이 만든 외삽 오류를 물리로 걸러낼 수 있는 유일한 단계입니다. 그래서 도킹 전에는 재도킹 검증부터 확인합니다.

수용체는 6N7A 체인 B로 준비했습니다. KEV, 물, 글리세롤을 제거하고 인산화 타이로신 PTR1034/1035는 유지했으며 대체 구조 1개만 남겼습니다. 총 2,355원자입니다. 결정 리간드 KEV는 따로 분리 저장했습니다. 28원자 31결합, RDKit 검증 통과, C19H17ClN6O2, 396.84 Da. 탐색 상자는 KEV 기준 자동 상자로 중심 (12.985, 25.442, 21.448), 크기 16.25 × 18.55 × 13.21 Å입니다.

도킹 대상은 대조군이 들어간 479개입니다.

| 역할 | 개수 | 왜 | 근거 |
|---|---:|---|---|
| positive_approved | 9 | 시판 JAK 억제제. 안 나오면 설정 틀림 | `experiment/docking/docking_set.csv`, `experiment/docking/docking_set_summary.json` |
| positive_known | 40 | 실측 선택성 확인된 것 | 위 동일 |
| negative_implausible | 30 | 상위권의 펩타이드·거대고리. 도킹이 걸러내야 함 | 위 동일 |
| candidate | 400 | 실제 제안 | 위 동일 |

재도킹 검증은 1순위 포즈 RMSD ≤ 2.0 Å이 통과 조건입니다. 실패하면 6N77로 재시도합니다. 이 검증이 끝나야 후보 도킹을 읽을 수 있습니다.

도킹은 현재 실행 중입니다. 재도킹 검증, 479개 도킹, 역할별 비교는 아직 결과가 없습니다. 결과를 만들어 쓰지 않습니다.

- 재도킹 검증: `experiment/docking/redock_KEV_result.json` — 실행 중, 파일 없음
- 후보 도킹 점수: `experiment/docking/docking_set_scores.csv` — 실행 중, 파일 없음
- 도킹 실행 기록·명령: `experiment/docking/docking_set_docking_result.json` — 실행 중, 파일 없음

미실행으로 표기합니다.

Colab 노트북은 `notebooks/gnina_docking_colab.ipynb`에 있습니다. 저장소 clone만으로 입력이 다 갖춰지고, 검증 실패 시 실제로 멈추는 차단 장치가 들어 있습니다. 런타임을 T4 GPU로 바꾸고 위에서부터 실행하면 됩니다.

도킹 점수는 역할별로 비교해야 합니다. 음성 대조군(implausible)이 승인 약물만큼 점수를 받았다면 도킹이 아무것도 걸러내지 못한 것이고, 그 결과도 그대로 보고합니다.

근거: `docs/receptor_preparation.md`, `experiment/receptor/6N7A_B_preparation.json`, `experiment/receptor/6N7A_B_receptor.pdb`, `experiment/receptor/6N7A_B_KEV_reference.sdf`, `experiment/docking/docking_set.csv`, `experiment/docking/docking_set_summary.json`, `experiment/docking/docking_set_preparation.json`, `experiment/docking/redock_KEV_result.json`(미실행), `experiment/docking/docking_set_scores.csv`(미실행), `experiment/docking/docking_set_docking_result.json`(미실행).

## 9. 최종 후보 구조와 순위 근거

최종 후보 2,000개는 예측 JAK1 ≥ 7.0, 예측 선택성 순으로 확정했습니다. 예측 선택성은 1.62에서 3.82 사이입니다.

후보는 세 갈래로 나눠서 읽어야 합니다.

1. **이미 아는 화합물 236개(11.8%)** — `in_training = True`. 발굴이 아니라 회수입니다. `final_candidates.csv`의 `in_training` 열로 구분합니다.
2. **모델 적용 범위 밖 1,620개(81%)** — 학습 화합물과의 최근접 Tanimoto 중앙값 0.268, 0.40 미만. 예측이 아니라 외삽입니다.
3. **상위 100위의 구조 이상 14개** — 키나아제 억제제로 보기 어려운 구조입니다.

상위권 구조가 모두 믿을 만한 것은 아닙니다. 6~10위는 같은 분자의 입체이성질체 다섯 개입니다. 따라서 최종 후보를 "치료제"로 설명하지 않습니다. 결합할 것으로 예측된 화합물이고, 도킹이 그 가설을 검증하는 단계입니다. 도킹 결과가 나오기 전까지는 구조 단위로 순위를 확정하지 않습니다.

근거: `experiment/screening_full/final_candidates.csv`, `experiment/screening_full/selectivity_summary.json`, `experiment/screening_full/applicability_summary.json`.

## 10. 한계와 다음 검증 단계

이 보고서의 모든 예측값은 실험·임상 검증 결과가 아닙니다. 경고나 점수는 들여다볼 화합물을 가리키는 것이지, 위험하거나 효능이 입증된 화합물을 가리키는 것이 아닙니다.

반드시 함께 써야 하는 한계가 세 가지입니다.

1. 후보의 81%가 모델 적용 범위 밖입니다. 학습 화합물과의 최근접 Tanimoto 중앙값이 0.268입니다. 순위표는 결과가 아니라 가설입니다.
2. 후보의 11.8%는 학습에 쓴 화합물입니다. 발굴이 아니라 회수입니다. `in_training` 열로 구분합니다.
3. hERG와 ClinTox는 후보 선별에 쓸 수 없습니다. 승인된 JAK 억제제가 후보만큼, 혹은 더 많이 걸립니다. 계열 특성입니다.

다른 한계도 있습니다. ADMET 참조 집단이 DrugBank 승인 약물 전체라 적응증과 투여 경로가 제각각입니다. JAK 억제제만으로 좁히면 기준이 또 달라질 수 있습니다. 90백분위는 근거가 "승인 약물 대부분보다 나쁘면 들여다볼 만하다" 정도이지 규제 기준이 아닙니다.

도킹은 아직 실행되지 않았습니다. Colab에서 `notebooks/gnina_docking_colab.ipynb`를 T4 GPU로 실행해야 다음 단계가 열립니다. 재도킹 검증이 통과하면 479개를 도킹하고 역할별로 비교합니다. 실패하면 6N77로 재시도합니다. 음성 대조군이 승인 약물만큼 점수를 받으면 도킹이 걸러내지 못한 것이고, 그 결과도 그대로 보고합니다.

선택지로 REINVENT4를 통한 화학 공간 확장이 남아 있습니다. 소스는 준비되어 있으나 CPU 비용이 미검증 상태입니다. 사용 여부는 결정되지 않았습니다.

근거: `docs/admet_calibration.md`, `experiment/screening_full/applicability_summary.json`, `experiment/screening_full/final_candidates.csv`, `docs/progress.md`, `docs/environment_setup.md`, `notebooks/gnina_docking_colab.ipynb`, `experiment/benchmark_admet_5core_metadata.json`, `experiment/benchmark_gnina_5core_metadata.json`.

---

*이 PC 실측: CPU 8논리코어/4물리코어, RAM 7.72GB, CUDA 없음, Docker 없음.*
*벤치마크 두 건(ADMET-AI 5코어, GNINA 단일 리간드)은 다른 PC에서 측정한 값입니다.*
*도킹 관련 항목은 실행 중입니다 — 결과를 만들어 쓰지 않았습니다.*
