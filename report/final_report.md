# 류마티스 관절염 JAK1 억제 후보 가상 스크리닝 최종 보고서

---

## 1. 한 줄 요약과 최종 후보

ChEMBL 제공 290만 개 화합물에서 시작해 리간드 기반 예측과 ADMET 경고를 거친 뒤 **최종 후보 2,000개**를 확정했다. 이 중 236개(11.8%)는 학습에 쓴 화합물이고 81%는 모델 적용 범위 밖이다. 이 순위표는 결과가 아니라 가설이며, 도킹 **479개**로 그 가설을 물리로 검증했다. 도킹은 대조군을 갈랐지만(AUC 0.911) 리간드 모델 순위와는 상관이 +0.019로 사실상 무관했고, 양쪽을 모두 통과한 후보는 **400개 중 4개**다.

| 단계 | 남은 수 |
|---|---:|
| 입력 | 2,897,819 |
| Ro5 통과 | 2,502,039 |
| 골격 대표 | 1,050,446 |
| 예측 JAK1 ≥ 7.0 + 선택성 순 | 2,000 |
| 그중 in_training | 236 (11.8%) |

화학 공간은 REINVENT4로 한 번 더 넓혔다. 씨앗 없이 만든 분자와 위 네 화합물을 씨앗으로 만든 분자를 **같은 필터**에 넣어 비교한 결과가 10장이다.

근거: `experiment/screening_full/full_library_summary.json`, `experiment/screening_full/selectivity_summary.json`, `experiment/screening_full/admet_summary.json`, `experiment/screening_full/applicability_summary.json`.

## 2. 질병·하위유형·타겟·안티타겟·PDB 구조 선정 근거

질환은 류마티스 관절염(MONDO_0008383), 하위유형은 혈청형이 아니라 치료 단계로 정의했다. 승인된 JAK 억제제가 실제 적응증을 갖는 csDMARD 불충분 반응 중등도–중증 활동성 환자다. 타겟은 JAK1(억제)이다. TYK2보다 학습 데이터가 약 1.7배 많다(ChEMBL 고유 화합물 10,256개 대 5,920개). 안티타겟은 JAK2로, JAK1·JAK2 공통 화합물이 8,278개(JAK1 집합의 80.7%)다. TYK2를 안티타겟으로 쓰면 공통 화합물은 3,288개(실제로는 JAK1 집합 기준 32.1%)에 그친다. PDB 구조는 6N7A다. X-ray 1.33 Å, 변이 없음, JH1 키나아제 도메인(잔기 854–1154), 약물 크기 리간드 KEV 하나뿐이라 탐색 상자 기준이 모호하지 않다. 백업은 6N77이다.

| 항목 | 근거 | 값/사실 |
|---|---|---|
| 후보 범위 | `docs/target_selection_audit/README.md` | 질환·타겟 22개 비교(21개 ChEMBL 조회) → JAK1 (JAK2 선택성 축) |
| 질병 | `docs/target_selection.md` | 류마티스 관절염 MONDO_0008383 |
| 하위유형 | `docs/target_selection.md` | csDMARD 불충분 반응, 중등도–중증 활동성 |
| 타겟 | `experiment/target_audit/target_candidates.csv` | JAK1, RA 연관 0.719, 임상 근거 0.993 |
| TYK2 비교 | `experiment/target_audit/target_comparison_TYK2_vs_JAK1.csv` | TYK2 고유 5,920개 < JAK1 10,256개 |
| JAK1 vs JAK2 | `experiment/target_audit/target_comparison_JAK1_vs_JAK2.csv` | JAK1 고유 10,256 / JAK2 12,478 |
| 공통 화합물 | `experiment/target_audit/target_comparison_JAK1_vs_JAK2_overlap.json` | 8,278개 |
| ChEMBL 활성 검산 | `experiment/chembl_activity_count_audit.csv` | 원시 14,601 → 고유 10,256, assay 583 |
| PDB 선정 | `experiment/rcsb_top5_structure_audit.csv`, `experiment/target_audit/JAK1_receptor_candidates.csv` | 6N7A (1.33Å, KEV 1개) |
| 수집 출처·시각 | `experiment/target_audit/provenance.json`, `experiment/target_audit/JAK1_receptor_provenance.json` | 기록 있음 |

## 3. 계산 자원 제약과 모델 선택

이 PC 실측값은 CPU 8논리코어/4물리코어, RAM 7.72GB, CUDA 없음, Docker 없음이다. 활성 모델은 두 타겟에 지문 MLP와 메시지 전달 GNN을 모두 학습해 비용과 성능을 재고, 스크리닝에는 지문 MLP를 썼다(5.1). 선택성이 두 예측의 차이라 아키텍처가 같아야 하고, GNN은 20만 개 라이브러리를 이 PC에서 돌릴 수 없다.

| 벤치마크 | 환경 | 값 | 주의 |
|---|---|---|:---|
| ADMET-AI 처리량 | CPU 5코어(다른 PC) | 10,000개 예측에 470.95초, 약 21.2개/초, 290만 개 추정 약 37.9시간 | 이 PC 실측 아님 |
| GNINA 단일 리간드 | CPU 5코어(다른 PC) | 1개 리간드 2.67초 | 이 PC 실측 아님 |

주의: 위 두 벤치마크는 이 PC가 아니라 다른 PC에서 측정한 값이다. 이 PC 실측과 섞어 쓰지 않는다.

![모델 비용 대비 성능](../experiment/figures/model_cost.png)

근거: `experiment/run_environment.json`, `experiment/benchmark_admet_5core_metadata.json`, `docs/benchmark_admet_5core.md`, `experiment/benchmark_gnina_5core_metadata.json`, `docs/benchmark_gnina_5core.md`, `experiment/figures/model_cost.png`.

## 4. 라이브러리 전처리와 스크리닝

입력 출처를 SHA-256으로 기록했다. ChEMBL 파일 `chembl_37_id_smiles.zip`, 해시 `fc7552122ff73bde8e7483ade70959aaede2b8c9e7998c4585812f2309d82416`. 전체 290만 개 스크리닝은 병렬 16샤드, 1,274.8초, 초당 약 2,310개였다. 수지 검산은 입력 = 오류 + Ro5 탈락 + Ro5 통과가 16샤드 각각과 합계에서 모두 일치했다. 재시작 안전성도 확인했다(중단 후 재실행 0.98초, 산출 SHA-256 동일). 먼저 512개 표본으로 파이프라인을 검산했다(Ro5 후 453개 통과, 골격 대표 후 449개).

| 단계 | 남은 수 | 근거 |
|---|---:|---|
| 입력 | 2,897,819 | `experiment/inputs_manifest.csv` |
| SMILES 오류 | 15 | `experiment/screening_full/full_library_summary.json` |
| Ro5 통과 | 2,502,039 | 위 동일 |
| Ro5 탈락 | 395,765 | 위 동일 |
| 고유 Murcko 골격 | 781,760 | 위 동일 |
| 대표 화합물 | 1,050,446 | 위 동일 |
| 512 표본 Ro5 통과 | 453 | 검산용 |
| 512 표본 골격 대표 | 449 | 검산용 |

![단계별 후보 수 변화](../experiment/figures/screening_funnel.png)

![물성 분포](../experiment/figures/property_distributions.png)

근거: `experiment/inputs_manifest.csv`, `experiment/filtering_summary.csv`, `experiment/screening/counts.json`, `experiment/screening/audit.csv`, `experiment/screening/representatives.csv`, `experiment/screening_full/full_library_summary.json`.

## 5. 사용한 모델별 입력·출력·검증 분할·성능·역할

### 5.1 활성 모델 — 두 구조를 두 타겟에 모두 학습

ChEMBL에서 엄격한 필터(IC50/Ki/Kd, relation '=', 단위 nM, pChEMBL 존재, 유효성 주석 없음)로 모았다. 분할은 골격 단위(fold = sha256(scaffold) % 10, test=0, valid=1, train≥2)이고, JAK1·JAK2 공통 화합물이 같은 fold로 가도록 규칙을 공유해 선택성 비교가 한쪽 모델의 학습 화합물 위에서 계산되지 않게 했다. 분할 간 골격 겹침은 0이다.

| 타겟 | 원시 | 고유 | assay | pChEMBL 중앙값 | train / valid / test |
|---|---:|---:|---:|---:|---|
| JAK1 | 14,601 | 10,256 | 583 | 8.02 | 8,077 / 980 / 1,199 |
| JAK2 | 17,783 | 12,478 | 861 | 7.36 | 9,894 / 1,153 / 1,431 |

| 타겟 | 모델 | RMSE | MAE | R² | 피어슨 | 시간 |
|---|---|---:|---:|---:|---:|---:|
| JAK1 | 지문 MLP | 0.6608 | 0.4887 | 0.7341 | 0.8607 | 61.5초 |
| JAK1 | GNN | **0.6583** | 0.4924 | **0.7361** | 0.8584 | 547.7초 |
| JAK2 | 지문 MLP | 0.7396 | 0.5555 | 0.5371 | 0.7514 | 132.5초 |
| JAK2 | GNN | **0.7190** | **0.5427** | **0.5625** | **0.7578** | 1,996.9초 |

GNN이 두 타겟 모두에서 앞섰지만 폭이 비용에 못 미친다. JAK1은 9배를 써서 RMSE 0.4%, JAK2는 15배를 써서 2.8% 줄였다. 시간은 타겟마다 같은 세션·같은 1스레드 설정에서 쟀으므로 타겟 안에서의 배수는 비교 가능하다.

**스크리닝은 두 타겟 모두 지문 MLP로 돌렸다.** 선택성 점수가 JAK1 예측에서 JAK2 예측을 뺀 값이라 두 타겟이 같은 아키텍처여야 하고, 20만 개 라이브러리에 GNN을 쓰면 이 PC에서 끝나지 않는다. GNN은 그 선택이 무엇을 포기한 것인지 재기 위해 학습했고, 포기한 양이 위 표의 마지막 두 열이다.

근거: `experiment/activity_data/JAK1_activities.csv`, `experiment/activity_data/JAK2_activities.csv`, `experiment/activity_model/JAK1_model_summary.json`, `experiment/activity_model/JAK2_model_summary.json`.

### 5.2 활성 예측 대 실측

JAK1 테스트셋에서 예측과 실측을 비교했다. 예측이 실측을 따라가지만 동일 선상에 있지는 않다.

![활성 모델 예측 대 실측](../experiment/figures/activity_parity.png)

근거: `experiment/activity_model/JAK1_test_predictions.csv`, `experiment/figures/activity_parity.png`.

### 5.3 선택성 점수와 후보 확정

선택성 점수는 예측 JAK1 pChEMBL − 예측 JAK2 pChEMBL다. 두 값을 뺐기 때문에 두 예측의 오차가 함께 커진다. 개별 활성 상관이 JAK1 r=0.855, JAK2 r=0.865인데 선택성은 r=0.505로 떨어진다. 105만 개 대표 채점에 315.7초(약 3,327개/초)가 걸렸다. 예측 JAK1 ≥ 7.0인 화합물만 남기고 선택성이 높은 순으로 2,000개를 확정했다. 선별된 후보의 예측 선택성은 1.62–3.82다.

| 지표 | 값 |
|---|---:|
| 대표 채점 | 315.7초, 약 3,327개/초 |
| 후보 수 | 2,000 |
| 예측 JAK1 ≥ 7.0 | 선별 기준 |
| 예측 선택성 범위 | 1.62 – 3.82 |
| 평균 예측 JAK1 | 5.14 |
| 평균 선택성 | -0.17 |
| 선택성 상관 (예측 vs 실측, 175개) | r = 0.505 |
| 선택성 MAE | 0.343 |

![선택성 분포](../experiment/figures/selectivity_distribution.png)

근거: `experiment/screening_full/selectivity_summary.json`, `experiment/screening_full/selectivity_shortlist.csv`, `experiment/figures/selectivity_distribution.png`.

### 5.4 용해도 회귀 — 수업 예제 기준선 재현 (후보 선별에 쓰지 않음)

수업 예제의 ESOL(Delaney) MLP를 같은 512개 표본에 돌렸다. 후보를 고르려는 것이 아니라 **같은 입력에 같은 답이 나오는지 보려는 검산**이고, Ro5 통과가 예제와 453개로 일치했다. 대표 수 차이(449 대 442)는 골격당 2개를 남기는 규칙 차이다. 290만 전수 스크리닝과 9장 후보에는 쓰지 않았다.

| 지표 | 값 | 예제 |
|---|---:|---:|
| test MAE | 0.700 | 0.70 |
| test R² | 0.846 | 미보고 |
| logS > -4.0 통과 | 124 / 449 | 121 / 442 |

근거: `experiment/screening/solubility_metrics.json`, `experiment/screening/solubility.csv`.

## 6. ADMET 기준값 보정

처음에는 분류 지표에 0.5를 넘으면 경고로 잡았다. 결과는 후보 2,000개 중 경고 0개가 2개뿐이었다. DILI 91.3%, hERG 85.2%, CYP3A4 저해 73.7%, BBB 71.7%가 걸렸다. 이 정도면 후보가 나쁜 게 아니라 기준이 틀렸다고 봐야 한다. ChEMBL mechanism에서 JAK1 억제제로 등록된 15종(phase 4 9종 포함)을 같은 방식으로 예측했다.

| 지표 | 후보 2,000개 | 승인 약물 15종 |
|---|---:|---:|
| DILI | 91.3% | 93.3% |
| BBB | 71.7% | 73.3% |
| hERG | 85.2% | 66.7% |
| ClinTox | 42.1% | 46.7% |

경고 0개인 승인 약물이 하나도 없었다. 이 기준은 후보를 거르는 게 아니라 JAK 억제제 계열 전체를 거르고 있었다. 원인은 분류 모델 출력이 학습 데이터 클래스 비율을 따르기 때문이다. hERG와 DILI는 원래 차단제·간손상 사례가 많이 실려 있어 출력이 높은 쪽으로 쏠린다. 0.5가 "절반"을 뜻하지 않는다. 실제로 공결정 리간드 KEV의 BBB_Martins 예측은 0.718로, 승인 약물 분포에서 47.9백분위다. 0.5 기준이면 경고지만 참조 분포에서는 중간이다. ADMET-AI에는 DrugBank 승인 약물 참조 데이터가 기본 탑재돼 백분위를 함께 돌려주는데, 처음에 `drugbank_path=None`으로 그 기능을 꺼놓고 있었다.

고친 기준은 **승인 약물의 90%보다 나쁘면 경고**다. 같은 승인 약물 15종으로 검증하면, 0.5 기준에서는 경고 0개 0종, 2개 이하 4종이었는데 백분위 기준에서는 경고 0개 6종, 2개 이하 14종, BBB 경고 0%가 된다. 보정 뒤에야 경고가 구별력을 가진다.

보정 후 후보 2,000개 중 경고 0개 277개, 경고 2개 이하 1,558개다. 실행은 ADMET-AI 1.4.0, 별도 `.venv-admet` 환경, 98개 열(예측 49 + 승인약물 백분위 49), 예측 76.5초다. hERG와 ClinTox는 후보 선별에 쓸 수 없다. 승인된 JAK 억제제가 후보만큼, 혹은 더 많이 걸리기 때문이다. 계열 특성이지 후보의 결함이 아니다.

![후보 대 승인 약물 ADMET 경고율](../experiment/figures/admet_flags.png)

근거: `docs/admet_calibration.md`, `experiment/screening_full/admet_predictions.csv`, `experiment/screening_full/admet_summary.json`, `experiment/screening_full/approved_jak1_drugs.csv`, `experiment/screening_full/admet_reference/admet_summary.json`, `experiment/figures/admet_flags.png`.

## 7. 순위표 신뢰도 점검

### 7.1 적용 범위 — 후보의 81%는 모델 학습 범위 밖

활성 모델은 JAK1 활성이 이미 측정된 화합물만 보고 학습했다. 처음 보는 화합물에 대해서도 숫자는 나오지만 그 숫자가 보간인지 외삽인지 구분해주지 않는다. 표준 방법으로 쟀다. Morgan 지문(radius 2, 2048 bit) 위에서 학습 화합물과의 최근접 Tanimoto 유사도를 계산했다. 기준점으로 승인 JAK 억제제 15종을 같은 방법으로 쟀다. 승인 약물은 중앙 유사도 1.000, 외삽 6.7%다. 우리 후보는 거기서 한참 떨어져 있다. 상위권이라고 더 가깝지도 않다(상위 100위 75% 대 전체 81%). 순위표를 결과가 아니라 가설로 다뤄야 한다는 결론은 그대로다.

| 구간 | 개수 | 중앙 유사도 | 외삽(<0.40) |
|---|---:|---:|---:|
| 상위 100위 | 100 | 0.276 | 75.0% |
| 상위 500위 | 500 | 0.268 | 78.0% |
| 후보 전체 | 2,000 | 0.268 | 81.0% |
| 승인 JAK 억제제 15종 | 15 | 1.000 | 6.7% |

![학습 범위와의 거리](../experiment/figures/applicability_domain.png)

근거: `experiment/screening_full/applicability_summary.json`, `experiment/figures/applicability_domain.png`.

### 7.2 학습 화합물 혼입 — 11.8%는 이미 배운 것

ChEMBL 전체를 스크리닝했는데 학습 라벨도 거기서 나왔으니 당연한 결과다. 이 236개의 높은 점수는 예측이 아니라 암기다. 신규 후보와 섞어서 "발굴했다"고 말하면 안 된다. `final_candidates.csv`의 `in_training` 열로 구분해 두었다.

| 구분 | 개수 |
|---|---:|
| JAK1 학습 집합에 있던 것 | 209 |
| JAK2 학습 집합에 있던 것 | 202 |
| 둘 중 하나라도 본 것 | 236 (11.8%) |
| 상위 100위 중 | 20 |
| 상위 10위 중 | 3 |

근거: `experiment/screening_full/applicability_summary.json`, `experiment/screening_full/final_candidates.csv`(열 `in_training`).

### 7.3 절차 검증 — 절차는 끊김 없이 동작하나 일반화는 아님

양쪽 실측값이 있는 175개로 순위 매기는 절차 전체가 제대로 동작하는지 확인했다. 이건 독립적인 검증이 아니다. 모델이 이 화합물들의 라벨을 봤기 때문이다. 지문 생성 → 모델 → 차감 → 정렬로 이어지는 절차가 끊긴 데 없이 동작한다는 것까지만 말해준다. 그래도 한 가지는 새로 알려준다. 선택성 점수는 개별 활성 예측보다 본질적으로 noisy하고, 보고서에서 그렇게 다뤄야 한다.

| 항목 | 값 |
|---|---:|
| 실제 JAK1 선택적(실측 > 0) | 174/175 (99.4%) |
| 실측 선택성 10배 이상 | 172/175 (98.3%) |
| 예측 선택성 ↔ 실측 선택성 상관 | r = 0.505 |
| 선택성 MAE | 0.343 |

### 7.4 구조 타당성 — 상위 100위의 14%가 키나아제 억제제로 보기 어려움

6~10위를 차지한 다섯 개가 전부 같은 분자의 입체이성질체였다. 이황화 결합을 가진 고리형 뎁시펩타이드로 ATP 경쟁적 키나아제 억제제의 모습이 아니다. Morgan 지문은 기본적으로 입체화학을 무시하므로 다섯 이성질체가 같은 예측값을 받았다. 후보 2,000개 중 174개가 이렇게 다른 화합물과 예측값이 완전히 겹친다. 상위권에 몰려 있다. 모델이 학습 분포에서 먼 분자에 높은 점수를 주는 외삽 오류가 상위권에 몰림.

근거: `experiment/screening_full/applicability_summary.json`.

## 8. 도킹

도킹은 리간드 기반 모델이 만든 외삽 오류를 물리로 걸러낼 수 있는 유일한 단계다. 수용체는 6N7A 체인 B다. KEV·물·글리세롤을 제거하고 인산화 타이로신 PTR1034/1035는 유지했으며 대체 구조 1개만 남겼다(2,355원자). 탐색 상자는 결정 리간드 KEV 기준 자동 상자로 중심 (12.985, 25.442, 21.448), 크기 16.25 × 18.55 × 13.21 Å다. GNINA v1.3.3을 Colab에서 실행했다(exhaustiveness 4, num_modes 9, seed 13). 479개 전부를 돌리는 데 16.5시간이 걸렸다. 묶음 24개 중 20개는 CPU 2코어에서 분자당 134초, 4개는 T4 GPU에서 분자당 73초였다. 두 수는 서로 다른 분자를 돈 것이라 속도 비교가 아니다. 같은 분자 하나를 양쪽으로 돌려 잰 값은 GPU 30.6초 대 CPU 104.0초로 3.40배이고, 이 측정을 통과하지 못하면 도킹이 시작되지 않게 했다(`scripts/21_check_gpu.py`). 앞선 실행에서 GPU를 쓴다고 보고된 채 CPU로 5시간을 돈 적이 있어, 신호를 읽는 대신 시간을 재도록 바꿨다.

도킹 대상 479개에는 답을 이미 아는 대조군 79개를 섞어 앞쪽에 배치했다. 대조군이 먼저 끝나므로 중간에 끊겨도 핵심 질문의 답은 남는다.

| 역할 | 계획 | 도킹됨 | 왜 넣었나 |
|---|---:|---:|---|
| 승인 JAK 억제제 | 9 | 9 | 낮게 나오면 수용체 설정이 틀린 것 |
| 실측 활성 확인 | 40 | 40 | 양성 기준선 |
| 이상한 구조 | 30 | 30 | 도킹이 걸러내야 할 것 |
| 신규 후보 | 400 | 400 | 실제 제안 |

**479개 전부가 도킹됐다.** 런타임이 네 번 끊겼지만 20개 묶음마다 구글 드라이브에 저장했고, 다시 시작할 때 리간드 이름 목록을 대조해 같은 묶음만 건너뛰었다(`scripts/17_dock_in_chunks.py`). 끊김이 결과를 바꾸지 않았다는 근거는 묶음별 결과 파일 24개가 그대로 남아 있다는 것이다.

후보를 읽기 전에 재도킹 검증을 통과해야 한다. 결정 구조의 KEV를 떼어 같은 설정으로 다시 도킹해 1순위 포즈가 원래 자리로 돌아오는지 보는 것이고, 통과 조건은 RMSD ≤ 2.0 Å이다. 실패하면 후보 도킹을 읽지 않고 6N77로 재시도한다. 이 검증은 매 실행의 5단계에서 돌고 통과해야만 6단계로 넘어간다. **1순위 포즈 RMSD 0.316 Å으로 통과했다**(`experiment/docking/redock_KEV_result.json`). 그 파일에는 수용체·결정 포즈·입력 구조의 SHA-256과 실행 명령이 함께 들어 있어, 어떤 입력으로 무엇을 돌렸는지 나중에 대조할 수 있다.

### 8.1 어느 점수를 읽을지가 결론을 뒤집는다

GNINA는 포즈마다 네 숫자를 내는데 서로 일치하지 않는다. 대조군으로 각각을 채점했다. AUC는 양성 대조군과 음성 대조군을 하나씩 뽑았을 때 양성이 더 좋게 나올 확률이고, 0.5는 전혀 구분하지 못한다는 뜻이다.

| 점수 | AUC | 분자 크기와의 상관 |
|---|---:|---:|
| CNNscore (포즈가 결합 포즈일 확률) | **0.911** | −0.336 |
| CNN_VS (CNNscore × CNNaffinity) | 0.914 | −0.248 |
| CNNaffinity (예측 친화도) | 0.711 | **+0.287** |
| minimizedAffinity (Vina 점수) | 0.625 | +0.010 |

친화도 계열은 대조군을 거의 가르지 못한다. 분자가 클수록 높게 나오고, 음성 대조군이 바로 상위권에 올라온 거대고리·펩타이드이기 때문이다. 모델이 좋은 결합을 알아본 것이 아니라 큰 분자를 알아본 것이다. CNNscore는 반대로 크기가 클수록 낮아지며 대조군을 가른다.

표에서 가장 높은 것은 CNNscore가 아니라 CNN_VS(0.914)다. 차이는 +0.003이고, 같은 대조군 70개를 짝지어 4,000번 다시 뽑으면 95% 구간이 [−0.011, +0.019]로 0을 포함한다. 이 대조군 크기로는 두 점수를 구분할 수 없다. 그래서 더 높은 숫자가 아니라 성질로 골랐다. CNN_VS는 CNNscore에 CNNaffinity를 곱한 값이라 방금 기각한 크기 편향을 도로 들여오고, 0~1 확률이 아니라서 대조군 중앙값을 기준선으로 쓸 수 없다. 이후 모든 결과는 CNNscore로 읽는다.

처음 집계는 CNNaffinity 기본값으로 돌렸고, 그 표에서는 음성 대조군 중앙값 6.65가 승인 약물 7.35과 0.70밖에 차이 나지 않아 "도킹이 걸러내지 못했다"는 결론이 나왔다. 같은 분자들을 CNNscore로 읽으면 0.35 대 0.95로 벌어진다. 음성 대조군이 없었다면 그 숫자로 순위표를 만들고 틀린 줄도 몰랐을 것이다.

### 8.2 역할별 결과

승인 약물이 0.95로 가장 높아 수용체 준비와 탐색 상자가 맞았음을 보인다. 음성 대조군은 0.35로 내려가, 도킹이 실제로 거른다.

![역할별 CNNscore. 음성 대조군이 양성 대조군보다 중앙값 0.57 낮다](../experiment/figures/docking_roles.png)

| 역할 | n | 중앙값 | 상위 10% |
|---|---:|---:|---:|
| 승인 JAK 억제제 | 9 | 0.95 | 0.97 |
| 실측 활성 확인 | 40 | 0.93 | 0.98 |
| 이상한 구조 | 30 | **0.35** | 0.57 |
| 신규 후보 | 400 | **0.52** | 0.88 |

신규 후보 400개의 중앙값 0.52는 음성 대조군 0.35와 실측 활성 0.93 사이에, 그러나 음성 대조군 쪽에 가깝게 놓인다. 앞쪽 61개만 돌았을 때는 0.63이었고 나머지가 들어오며 0.52로 내려갔다. 순위가 낮은 쪽을 뒤에 돌렸으니 내려가는 방향 자체는 예상된 것이었지만, 폭은 그렇지 않았다. **후보 400개 중 137개(34.2%)는 음성 대조군 중앙값 이하다.** 리간드 모델이 제안한 것의 3분의 1은 이 포켓에 맞지 않는다는 뜻이다.

근거: `docs/receptor_preparation.md`, `experiment/receptor/6N7A_B_preparation.json`, `experiment/receptor/6N7A_B_receptor.pdb`, `experiment/receptor/6N7A_B_KEV_reference.sdf`, `experiment/docking/docking_set.csv`, `experiment/docking/docking_set_summary.json`, `experiment/docking/docking_scores_partial.csv`, `experiment/docking/docking_partial_summary.json`, `experiment/docking/score_comparison.json`, `experiment/figures/docking_roles.png`.

## 9. 최종 후보 구조와 순위 근거

최종 후보 2,000개는 예측 JAK1 ≥ 7.0, 예측 선택성 순으로 확정했다. 예측 선택성은 1.62에서 3.82 사이다. 7장에서 본 세 가지 — 회수 11.8%, 적용 범위 밖 81%, 상위 100위의 구조 이상 14개 — 가 모두 이 순위표에 걸린다.

상위권 구조가 모두 믿을 만한 것은 아니다. 6~10위는 같은 분자의 입체이성질체 다섯 개다. 따라서 최종 후보를 "치료제"로 설명하지 않는다. 결합할 것으로 예측된 화합물이고, 도킹이 그 가설을 검증하는 단계다.

### 9.1 도킹은 이 순위를 지지하지 않는다

후보 400개의 리간드 모델 순위와 CNNscore의 순위 상관은 **+0.019**다. 0에 가깝다는 것은 두 방법이 서로 다른 것을 보고 있다는 뜻이다. 리간드 모델은 학습한 활성 화합물과 닮았는지를 보고, 도킹은 이 포켓에 들어가는 모양인지를 본다. 둘이 일치할 이유가 없고, 실제로 일치하지 않았다.

![리간드 모델 순위와 CNNscore. 기울기가 없다](../experiment/figures/rank_vs_docking.png)

리간드 모델 상위 10개의 도킹 순위는 5위에서 309위까지 흩어지고, CNNscore는 0.26에서 0.95까지 벌어진다. 3위 화합물은 CNNscore 0.567로 400개 중 174위다.

| 기준 | 후보 400개 중 |
|---|---:|
| 승인 JAK 억제제 중앙값(0.95) 이상 | **4개 (1.0%)** |
| 실측 활성 중앙값(0.93) 이상 | 17개 (4.2%) |
| 이상한 구조 중앙값(0.35) 이하 | 137개 (34.2%) |

### 9.2 두 방법이 모두 통과시킨 후보

두 점수는 단위가 달라 평균 낼 수 없다. 대신 양쪽을 모두 통과한 것만 남겼다 — 리간드 모델이 후보로 올렸고(예측 JAK1 ≥ 7.0, 선택성 상위), 도킹에서 승인 약물 중앙값 이상을 받은 것이다. 고리 뼈대가 같은 것은 가장 높은 하나만 남겼다.

| CNNscore 순위 | 모델 순위 | ChEMBL ID | CNNscore | 예측 선택성 | 적용 범위 밖 |
|---:|---:|---|---:|---:|---|
| 1 | 180 | CHEMBL5566816 | 0.993 | 2.30 | 예 |
| 2 | 375 | CHEMBL3667476 | 0.972 | 2.11 | 아니오 |
| 3 | 232 | CHEMBL5918799 | 0.971 | 2.23 | 아니오 |
| 4 | 317 | CHEMBL4560226 | 0.957 | 2.16 | 아니오 |

네 개 모두 학습 집합에 없는 화합물이다. 그리고 **네 개 모두 리간드 모델 순위 180위 밖에서 나왔다.** 앞 절에서 그린 상위 8개 구조 중 이 기준을 통과한 것은 없다.

이것을 "도킹이 고른 네 개가 정답"으로 읽으면 안 된다. 400개를 한 점수로 걸러 네 개가 남았을 때, 그 네 개가 우연히 높은 점수를 받았을 가능성은 남는다. 할 수 있는 말은 여기까지다: 리간드 모델 순위만으로 상위 10개를 고르는 것보다, 두 방법이 모두 통과시킨 네 개를 먼저 보는 편이 근거가 하나 더 있다.

순위표 윗줄만 그리면 같은 계열의 유사체가 늘어선다. 고리 뼈대(원자 종류와 결합 차수를 지운 generic framework)가 서로 다른 것만 골라 상위 화합물을 그렸다. 8개 중 6개는 ATP 경쟁적 키나아제 억제제의 모습이지만, 순위 6위는 이황화 결합을 가진 고리형 뎁시펩타이드로 그 범주가 아니다. 그림 자체가 순위표를 가설로 다뤄야 하는 이유를 보여준다.

![고리 뼈대가 서로 다른 8개의 대표 후보 화합물](../experiment/figures/top_candidates.png)

근거: `experiment/screening_full/final_candidates.csv`, `experiment/screening_full/selectivity_summary.json`, `experiment/screening_full/applicability_summary.json`, `experiment/docking/candidates_ranked_by_docking.csv`, `experiment/docking/docking_rank_summary.json`, `experiment/figures/top_candidates.png`, `experiment/figures/rank_vs_docking.png`.

## 10. 화학 공간 확장 — REINVENT4 생성과 재평가

스크리닝은 ChEMBL에 있는 분자만 본다. 확장이 쓸모 있었는지는 만든 개수가 아니라 **같은 기준을 통과하는지**로 갈리므로, 생성 분자를 앞 장들이 쓴 스크립트에 그대로 넣었다.

REINVENT4 4.8.24를 두 방식으로 돌렸다. 하나는 PubChem prior에서 맨바닥부터 만드는 de novo, 하나는 9.2에서 두 방법이 모두 통과시킨 네 화합물을 씨앗으로 삼는 Mol2Mol이다. 둘 다 GPU 없이 CPU로 돌렸고, prior는 Zenodo 공개본으로 MD5가 배포 문서의 값과 일치한다.

| 단계 | de novo | 씨앗 기반 Mol2Mol | 적용한 기준 |
|---|---:|---:|---|
| 생성 시간 (CPU) | 75초 | 23분 35초 | seed 13 |
| 유효·고유 SMILES | 4,875 | 1,647 | RDKit 파싱 + 중복 제거 |
| Ro5 통과 | 4,477 | 1,424 | 위반 1개 이하 — 4장과 동일 |
| 예측 JAK1 ≥ 7.0 | 45 (1.01%) | 1,077 (75.6%) | 5.3과 동일한 모델·기준 |
| 고리 뼈대 | 2,199종 | 363종 | generic framework |
| 라이브러리와 겹친 구조 | 1개 | 5개 | 대표 1,050,446개와 대조 |

Mol2Mol 생성물과 씨앗의 Tanimoto는 중앙값 0.769이고 20.4%가 0.7 미만이다. 복사본이 아니라 변형된 구조다.

| 상위 후보 | 라이브러리 2,000 | de novo 45 | Mol2Mol 1,077 |
|---|---:|---:|---:|
| 적용 범위 밖 | 81.0% | 93.3% | 27.4% |
| 학습 화합물 혼입 | 236개 (11.8%) | 0개 | 0개 |
| 최고 예측 선택성 | 3.82 | 2.49 | 3.34 |

![왼쪽 — 씨앗을 준 쪽만 예측 활성이 통과 기준 오른쪽에 모인다. 오른쪽 — 씨앗을 준 쪽만 모델 적용 범위 안에 들어온다](../experiment/figures/reinvent_comparison.png)

씨앗을 주고 안 주고가 결과를 갈랐다. de novo prior는 PubChem을 배웠을 뿐 JAK1을 모르므로 활성 쪽으로 갈 이유가 없고, 통과율이 라이브러리의 3분의 1에 93.3%가 모델이 판단할 수 없는 영역이다. 씨앗 기반은 반대로 통과율 75.6%에 적용 범위 안이 72.6%여서, 실제 라이브러리(19%)보다도 모델이 말할 자격이 있는 분자들이다. 두 경로 모두 학습 화합물 혼입은 0개다.

다만 75.6%를 "좋은 후보를 많이 찾았다"로 읽으면 안 된다. 씨앗과 닮았으니 모델이 높게 보는 것이고, 모델이 씨앗을 높게 본 근거가 틀렸다면 1,077개가 함께 틀린다. 도킹으로 거르지 않았으므로 이들은 9.2의 네 화합물과 같은 수준의 근거를 갖지 않는다. 다음 단계는 강화학습 모드지만 돌리지 않았다. 보상으로 쓸 모델이 아직 7.1의 적용 범위 문제를 안고 있다.

근거: `experiment/reinvent/` 와 `experiment/reinvent/mol2mol/` (생성·채점·비교 JSON과 최종 후보), `scripts/25_evaluate_generated.py`, `scripts/26_figure_generated.py`, `docs/reinvent_run.md`.

## 11. 한계와 다음 검증 단계

이 보고서의 모든 예측값은 실험·임상 검증 결과가 아니다. 경고나 점수는 들여다볼 화합물을 가리키는 것이지, 위험하거나 효능이 입증된 화합물을 가리키는 것이 아니다.

반드시 함께 써야 하는 한계가 세 가지다. 앞의 두 가지는 7장에서 수치로 보였다 — 적용 범위 밖 81%, 학습 화합물 회수 11.8%(상위 10위 중 3개). 세 번째는 hERG와 ClinTox를 후보 선별에 쓸 수 없다는 것이다. 승인된 JAK 억제제가 후보만큼, 혹은 더 많이 걸리는 계열 특성이기 때문이다.

ADMET 기준에도 한계가 있다. 참조 집단이 DrugBank 승인 약물 전체라 적응증과 투여 경로가 제각각이고, JAK 억제제만으로 좁히면 기준이 또 달라진다. 90백분위는 "승인 약물 대부분보다 나쁘면 들여다볼 만하다" 정도이지 규제 기준이 아니다.

**도킹 479개는 끝났지만 그것이 검증의 끝은 아니다.** CNNscore는 이 수용체에서 대조군을 가르는 것이 확인된 점수이지 결합 상수가 아니고, 9.2의 네 화합물도 세포 수준 실험 없이는 가설이다. 다음 단계는 그 네 개와 리간드 모델 상위권 일부를 함께 JAK1 효소 활성 분석에 걸어, 두 방법 중 어느 쪽이 맞았는지를 실측으로 가르는 것이다.

근거: `docs/admet_calibration.md`, `experiment/screening_full/applicability_summary.json`, `experiment/screening_full/final_candidates.csv`, `docs/progress.md`, `docs/environment_setup.md`, `notebooks/docking_colab.ipynb`, `experiment/benchmark_admet_5core_metadata.json`, `experiment/benchmark_gnina_5core_metadata.json`.

## 12. 참고문헌

괄호 안은 이 보고서에서 쓴 곳이다.

| # | 출처 |
|---:|---|
| 1 | Zdrazil B, et al. The ChEMBL Database in 2023. *Nucleic Acids Res* 2024;52:D1180. 10.1093/nar/gkad1004 (4·5장) |
| 2 | Zak M, et al. Highly potent JAK1/2 inhibitors blocking IL-13 signaling. *Bioorg Med Chem Lett* 2019;29:1522. 10.1016/j.bmcl.2019.04.008 (PDB 6N7A 원 논문, 2·8장) |
| 3 | McNutt AT, et al. GNINA 1.3. *J Cheminform* 2025;17:28. 10.1186/s13321-025-00973-x (8장, v1.3.3 사용) |
| 4 | McNutt AT, et al. GNINA 1.0. *J Cheminform* 2021;13:43. 10.1186/s13321-021-00522-2 (8.1 CNN 점수 정의) |
| 5 | Trott O, Olson AJ. AutoDock Vina. *J Comput Chem* 2010;31:455. 10.1002/jcc.21334 (8.1 `minimizedAffinity`) |
| 6 | Swanson K, et al. ADMET-AI. *Bioinformatics* 2024;40:btae416. 10.1093/bioinformatics/btae416 (6장, v1.4.0 사용) |
| 7 | Knox C, et al. DrugBank 6.0. *Nucleic Acids Res* 2024;52:D1265. 10.1093/nar/gkad976 (6장 보정 참조 집단) |
| 8 | Rogers D, Hahn M. Extended-connectivity fingerprints. *J Chem Inf Model* 2010;50:742. 10.1021/ci100050t (5장 Morgan 지문) |
| 9 | Bemis GW, Murcko MA. The properties of known drugs. 1. *J Med Chem* 1996;39:2887. 10.1021/jm9602928 (4장 골격, 5장 분할) |
| 10 | Lipinski CA, et al. *Adv Drug Deliv Rev* 2001;46:3. 10.1016/S0169-409X(00)00129-0 (4장 Ro5) |
| 11 | Loeffler HH, et al. Reinvent 4: Modern AI-driven generative molecule design. *J Cheminform* 2024;16:20. 10.1186/s13321-024-00812-5 (10장, v4.8.24 사용) |
| 12 | Delaney JS. ESOL. *J Chem Inf Comput Sci* 2004;44:1000. 10.1021/ci034243x (5.4 용해도 학습 데이터) |

소프트웨어·자원: RDKit, PyTorch 2.14.1, RCSB PDB 6N7A, UniProt P23458, Open Targets MONDO_0008383, REINVENT4 prior 2종 — de novo · Mol2Mol (Zenodo 10.5281/zenodo.15641296). 내려받은 파일의 SHA-256 은 `experiment/inputs_manifest.csv` 에 있다.

---

*이 PC 실측: CPU 8논리코어/4물리코어, RAM 7.72GB, CUDA 없음, Docker 없음.*
*벤치마크 두 건(ADMET-AI 5코어, GNINA 단일 리간드)은 다른 PC에서 측정한 값이다.*
*도킹 479개 전부 완료(대조군 79·후보 400). Colab T4/CPU에서 16.5시간, 묶음 24개.*
