# 가상 스크리닝 최종 보고서

## 1. 한 줄 요약과 최종 후보

류마티스 관절염(중등도–중증, csDMARD 불충분 반응) 치료제 후보물질로 JAK1 억제제 2,000개를 ChEMBL 전체 2,897,819개 화합물에서 걸러냈다. 이 중 상위 400개에 대해 구조 기반 도킹을 준비했으나, **도킹 결과는 아직 실행 중**이라 이 보고서에는 포함하지 않는다. 후보가 좁혀진 근거는 리간드 기반 예측(용해도·활성·선택성)과 ADMET 경고의 조합이며, 그 예측값의 신뢰 한계(적용 범위·학습 화합물 혼입·구조 타당성)를 함께 제시한다.

## 2. 질병·하위유형·타겟·안티타겟·PDB 구조

### 질병과 하위유형

류마티스 관절염(MONDO_0008383)을 선택했고, 하위유형은 혈청형(ACPA 양성/음성)이 아니라 **승인된 JAK 억제제가 실제로 적응증을 갖는 환자군**—중등도–중증 활동성, 메토트렉세이트 등 csDMARD에 불충분 반응한 성인—으로 정의했다. 이유는 두 가지다. 첫째, ACPA 양성·음성 하위유형 어느 쪽에도 JAK1이 상위 50위 연관 타겟으로 등장하지 않는다. 둘째, JAK1의 연관 근거는 상위 RA 개념에서 임상·승인약 중심(임상 근거 0.993)이기 때문에, 유전적 근거로 하위유형을 좁히면 JAK1과의 연결이 근거 없이 끊긴다([docs/target_selection.md](docs/target_selection.md)). 이 하위유형 정의는 아래 4절의 승인 약물 목록이 근거다.

### 타겟과 안티타겟

타겟은 **JAK1**(UniProt P23458, CHEMBL2835), 조절 방향은 **억제**다. 선정 이유는 학습 데이터량(JAK1 고유 화합물 10,256개, Murcko 골격 3,864종, assay 583개 vs 후보 TYK2 5,920개·2,290골격), 약물 크기 리간드를 포함한 2.0 Å 이하 X-ray 구조 12개 이상, 그리고 시판 JAK 억제제의 존재다. ChEMBL mechanism 기준 JAK1 표기의 phase 4 약물 전부(바르시티닙·우파다시티닙·필고티닙·룩솔리티닙·아브로시티닙·모멜로티닙·데우룩솔리티닙)가 INHIBITOR이며, RA 적응증 약물의 존재도 이를 뒷받침한다([docs/target_selection.md](docs/target_selection.md)).

안티타겟은 **JAK2**(CHEMBL2971)다. JAK2 억제는 EPO·TPO 신호를 함께 막아 빈혈·혈소판감소 위험과 연결된다. 두 타겟 모두 측정된 화합물이 8,278개(JAK1 집합의 80.7%, JAK2 집합의 66.3%)로 많아 선택성 축을 직접 만들 수 있다([docs/target_selection.md](docs/target_selection.md)).

### PDB 구조

6N7A(X-ray, 1.33 Å, Homo sapiens, UniProt 854–1154 JH1 키나아제 도메인, 변이 none_reported, 공결정 리간드 KEV 397 Da, 경쟁 헤테로 그룹 없음)를 주 구조로 골랐다. 2.0 Å 이하 후보 12개 중 해상도가 가장 높고 변이가 없으며 약물 크기 리간드가 정확히 하나뿐이라 `--autobox_ligand` 기준이 모호하지 않다. 백업 구조는 6N77(1.64 Å, 같은 854–1154 WT, 리간드 KEJ 383 Da)이다([docs/target_selection.md](docs/target_selection.md), [experiment/rcsb_top5_structure_audit.csv](experiment/rcsb_top5_structure_audit.csv), [experiment/target_audit/JAK1_receptor_candidates.csv](experiment/target_audit/JAK1_receptor_candidates.csv)).

## 3. 계산 자원 제약과 모델 선택

이 PC의 실측 자원은 **CPU 8코어(물리 4코어), RAM 7.72 GB, CUDA 없음, Docker 없음**이다([experiment/run_environment.json](experiment/run_environment.json)). GPU가 없으므로 도킹은 GNINA 릴리스 바이너리를 Colab T4 GPU에서 돌리는 경로로 잡았다([docs/progress.md](../docs/progress.md)). ADMET-AI와 GNINA의 처리량 수치는 **다른 PC에서 측정한 값**이며, 이 PC 실측과 섞어 쓰지 않는다.

모델 선택의 근거는 역할별로 다르다. 용해도 회귀는 빠른 baseline이 필요해 MLP로 충분했고, 타겟 활성 예측은 구조 정보를 쓸 수 있는 GNN과 빠른 지 fingerprint MLP를 비교해 GNN을 선택했다. JAK2는 GNN을 학습하지 않았고 지문 MLP만 썼다—이는 차감 선택성 점수가 두 모델의 출력을 같은 형식으로 요구하기 때문이다([experiment/activity_model/JAK1_model_summary.json](experiment/activity_model/JAK1_model_summary.json), [experiment/activity_model/JAK2_model_summary.json](experiment/activity_model/JAK2_model_summary.json)). 선택성 계산은 예측 결과를 서로 뺄 수 있어야 하므로 두 타겟에 같은 지문 MLP 계열을 사용한다([experiment/screening_full/selectivity_summary.json](experiment/screening_full/selectivity_summary.json)). 모델 비용 대비 성능은 [experiment/figures/model_cost.png](../experiment/figures/model_cost.png)에 정리했다.

## 4. 라이브러리 전처리와 스크리닝

입력 라이브러리는 ChEMBL 37의 ID–SMILES 파일(`data/chembl/chembl_37_id_smiles.zip`, SHA-256 `fc755212…`)이다([experiment/inputs_manifest.csv](experiment/inputs_manifest.csv)). 전체 2,897,819행을 병렬 16샤드로 스크리닝했다. 결과는 다음과 같다.

| 단계 | 개수 |
|---|---:|
| 입력 행 | 2,897,819 |
| SMILES 오류 | 15 |
| Ro5 탈락 (위반 ≤1) | 395,765 |
| Ro5 통과 | 2,502,039 |
| 고유 Murcko 골격 | 781,760 |
| 대표 화합물 (골격당 2개) | 1,050,446 |

수지는 샤드별로도 `입력 = 오류 + 탈락 + 통과`가 맞아 떨어진다([experiment/screening_full/full_library_summary.json](experiment/screening_full/full_library_summary.json)). 총 1,274.8초(스크리닝 1,254.2초, 병합 20.5초), 초당 2,310.4개 속도였다.

이 전처리에서 후보 수 변화의 핵심은 **Ro5로 395,765개 탈락, 골격 대표로 1,050,446개로 압축**된 것이다. 표본 512개로 파이프라인 검산을 먼저 했고(통과 453 → 골격 442 → 대표 449), 단계별 제외 사유는 [experiment/filtering_summary.csv](experiment/filtering_summary.csv)에 있다([experiment/screening/counts.json](experiment/screening/counts.json), [experiment/screening/audit.csv](experiment/screening/audit.csv)). 단계별 후보 수 변화는 [experiment/figures/screening_funnel.png](../experiment/figures/screening_funnel.png), 물성 분포는 [experiment/figures/property_distributions.png](../experiment/figures/property_distributions.png)에 나타냈다.

## 5. 사용한 모델별 입력·출력·검증 분할·성능·역할

### 용해도 회귀 (ESOL baseline)

용해도 회귀는 teaching 예제(`data/teacher_example_zip/delaney-processed.csv`)의 ESOL MLP다. 분할은 Murcko 골격 기준 GroupShuffleSplit(random_state=13), 훈련 1,025개·시험 103개. 시험 MAE 0.700, R² 0.846. 로그S 기준값 −4.0으로 449개 중 124개가 통과했다([experiment/screening/solubility_metrics.json](experiment/screening/solubility_metrics.json)). 역할은 **초기 물성 거르기**다.

### JAK1 활성 모델 (pIC50 예측)

입력은 ChEMBL에서 수집한 JAK1 활성 측정 10,256개([experiment/activity_data/JAK1_activities.csv](experiment/activity_data/JAK1_activities.csv)). 분할은 Bemis-Murcko 골격 기준, fold = sha256(scaffold) % 10, test=0, valid=1, train≥2로 했으며, JAK1·JAK2 공통 화합물이 같은 fold로 가도록 공유해 골격 간 누출을 없앴다—골격 중복 0이다([experiment/activity_model/JAK1_model_summary.json](experiment/activity_model/JAK1_model_summary.json), [experiment/activity_data/JAK1_summary.json](../experiment/activity_data/JAK1_summary.json) — **주: JAK1_summary.json은 저장소 루트에 없고 activity_data 아래에 있다**).

두 구조를 학습했다. 지문 MLP(Morgan r=2, 2048 bit)의 시험 RMSE 0.6608 / MAE 0.4887 / R² 0.7341 / Pearson 0.8607, 시간 61.5초. 메시지 전달 GNN은 시험 RMSE 0.6583 / MAE 0.4924 / R² 0.7361 / Pearson 0.8584, 시간 547.7초([experiment/activity_model/JAK1_model_summary.json](experiment/activity_model/JAK1_model_summary.json)). GNN이 근소하게 나았고 선택성 계산에 필요한 형식이 같으므로 GNN을 선택했다.

예측 대 실측 산점도는 [experiment/figures/activity_parity.png](../experiment/figures/activity_parity.png), 실측값은 [experiment/activity_model/JAK1_test_predictions.csv](../experiment/activity_model/JAK1_test_predictions.csv).

### JAK2 활성 모델 (pIC50 예측)

입력은 JAK2 활성 측정 12,478개([experiment/activity_data/JAK2_activities.csv](experiment/activity_data/JAK2_activities.csv)). 분할은 JAK1과 같은 골격 기준 방식(시험 1,431개, 훈련 9,894개, 유효 1,153개, 골격 중복 0)이다([experiment/activity_model/JAK2_model_summary.json](experiment/activity_model/JAK2_model_summary.json)). 여기서는 지문 MLP만 학습했고 시험 RMSE 0.7396 / MAE 0.5555 / R² 0.5371 / Pearson 0.7514, 시간 46.8초. JAK1보다 성능이 낮은 것은제출된 데이터의 분포·assay 수 차이(583 vs 861) 및 pChEMBL 중앙값 차이(8.02 vs 7.36)와 관련된다([docs/target_selection.md](../docs/target_selection.md)). 역할은 **JAK1 대비 활성 차이를 계산하기 위한 기준 예측**이다.

재현성 실측: 같은 설정으로 두 번 학습했을 때 예측 파일이 바이트 단위로 같았다([docs/progress.md](../docs/progress.md)). **주의: 예측된 pChEMBL은 모델 추정값이며 측정된 결합력이나 임상 효능이 아니다**([experiment/activity_model/JAK1_model_summary.json](../experiment/activity_model/JAK1_model_summary.json) `note`).

### 선택성 점수

선택성은 **예측 JAK1 pChEMBL − 예측 JAK2 pChEMBL**로 정의했다. 대표 화합물 1,050,446개를 채점하는 데 315.7초(초당 3,327.2개)가 걸렸다([experiment/screening_full/selectivity_summary.json](experiment/screening_full/selectivity_summary.json)). 규칙: 예측 JAK1 pIC50 ≥ 7.0을 바닥 기준으로 삼아 1,016,487개가 탈락, 33,959개가 eligible, 그중 예측 선택성 상위 2,000개를 후보로 확정했다. 후보군의 선택성 범위 최선은 3.82, 최악(후보 내)은 1.62였다([experiment/screening_full/selectivity_summary.json](experiment/screening_full/selectivity_summary.json)).

선택성 분포는 [experiment/figures/selectivity_distribution.png](../experiment/figures/selectivity_distribution.png). **중요: 개별 활성 예측은 상관 높지만(JAK1 r≈0.86, JAK2 r≈0.75) 선택성은 두 예측 오차를 합치기 때문에 상관이 r=0.505로 떨어진다(applicability_summary.json의 retrospective_check)**. 즉 선택성 점수는 개별 활성 예측보다 본질적으로 noisy하며, 보고서에서 그 점을 반복해서 다룬다.

## 6. ADMET 기준값 보정

처음에는 분류 지표에 0.5를 넘으면 경고로 잡았다. 그 결과 최종 후보 2,000개에서 DILI 91.3%, hERG 85.2%, CYP3A4 저해 73.7%, BBB 71.7%가 경고였고, **경고 0개인 후보가 2개뿐**이었다. 이 정도면 후보가 나빠서가 아니라 기준이 틀렸다고 판단했다([docs/admet_calibration.md](../docs/admet_calibration.md)).

확인 방법: 답을 아는 화합물—이미 시판 중인 JAK1 억제제(phase 4 등 15종)—을 같은 규칙에 넣었다. ChEMBL `mechanism.json`(CHEMBL2835)에서 구조를 수집했다. 결과는 아래 표다.

| 지표 | 후보 2,000개 | 승인 약물 15종 |
|---|---:|---:|
| DILI | 91.3% | 93.3% |
| BBB | 71.7% | 73.3% |
| hERG | 85.2% | 66.7% |
| ClinTox | 42.1% | 46.7% |

**경고 0개인 승인 약물이 하나도 없었다.** 이 기준은 후보를 거르는 게 아니라 JAK 억제제 계열 전체를 거르고 있었다([docs/admet_calibration.md](../docs/admet_calibration.md)). 원인은 분류 모델 출력이 학습 데이터의 클래스 비율을 따라가기 때문이다(hERG·DILI 데이터셋에 차단제·간손상 사례가 많아 출력이 높은 쪽으로 쏠림). ADMET-AI에는 DrugBank 승인 약물 참조 데이터가 기본 탑재돼 있어 예측과 함께 백분위를 돌려주는데, 처음에 `drugbank_path=None`으로 그 기능을 꺼놓고 있었던 것도 원인이다([docs/admet_calibration.md](../docs/admet_calibration.md)).

고친 기준: **승인 약물의 90%보다 나쁘면 경고**. 같은 승인 약물 15종으로 검증한 결과, 경고 0개 0종 → 6종, 경고 2개 이하 4종 → 14종, BBB 경고 73.3% → 0%로 바뀌었다([docs/admet_calibration.md](../docs/admet_calibration.md)).

고친 뒤 드러난 사실과 후보의 실제 약점:

| 지표 | 후보 | 승인 약물 | 해석 |
|---|---:|---:|---|
| CYP3A4_Veith | 45.6% | 13.3% | 후보의 실제 약점 |
| DILI | 31.4% | 13.3% | 후보의 실제 약점 |
| Solubility_AqSolDB | 15.8% | 0.0% | 후보의 실제 약점 |
| AMES | 10.9% | 0.0% | 후보의 실제 약점 |
| hERG | 18.6% | 20.0% | 계열 특성 — 차이 없음 |
| ClinTox | 39.3% | 46.7% | 계열 특성 — 후보가 오히려 나음 |
| BBB_Martins | 0.1% | 0.0% | 문제 없음 |

후보 2,000개 중 **경고 0개 277개, 경고 2개 이하 1,558개**다([experiment/screening_full/admet_summary.json](../experiment/screening_full/admet_summary.json)).

**hERG와 ClinTox는 후보 선별에 쓸 수 없다.** 승인된 JAK 억제제가 후보만큼, 혹은 더 많이 걸리기 때문이다. 계열 특성이지 후보 결함으로 해석하면 안 된다([docs/admet_calibration.md](../docs/admet_calibration.md)). 후보 대 승인 약물 경고율 그림은 [experiment/figures/admet_flags.png](../experiment/figures/admet_flags.png).

ADMET 예측값은 ADMET-AI 1.4.0, 별도 환경 `.venv-admet`(torch 2.5, numpy 1.26)에서 냈다. 후보 2,000개, 98개 열(지표 49 + 승인약물 백분위 49), 예측 76.5초, 모델 로딩 0.8초([experiment/screening_full/admet_summary.json](../experiment/screening_full/admet_summary.json)). ADMET-AI는 torch 2.5 / numpy 1.26을 고정하므로 학습 환경(`.venv`, torch 2.14.1)과 반드시 분리해야 활성 모델 재현성이 깨지지 않는다([docs/admet_calibration.md](../docs/admet_calibration.md)).

## 7. 순위표 신뢰도 점검

### 적용 범위

활성 모델은 JAK1 활성이 이미 측정된 화합물만 보고 학습했다. 처음 보는 화합물에 대해서도 숫자는 나오지만 보간인지 외삽인지 구분해주지 않는다. 표준 방법으로 쟀다—학습 화합물과의 최근접 Tanimoto 유사도, 모델이 실제로 쓰는 Morgan 지문(r=2, 2048 bit) 위에서.

| 구간 | 개수 | 중앙 유사도 | 외삽(<0.40) |
|---|---:|---:|---:|
| 상위 100위 | 100 | 0.276 | 75.0% |
| 상위 500위 | 500 | 0.268 | 78.0% |
| 후보 전체 | 2,000 | **0.268** | **81.0%** |
| ADMET 경고 0개 | 277 | 0.255 | 79.1% |

기준점: 승인 JAK 억제제 15종의 중앙 유사도 **1.000**, 외삽 6.7%. 우리 후보는 **0.268**, 외삽 81.0%다([experiment/screening_full/applicability_summary.json](../experiment/screening_full/applicability_summary.json)). 상위 100위라고 더 가깝지도 않다(75% vs 전체 81%). 모델이 학습 화합물과 닮은 것을 위로 올리는 게 아니라는 뜻이라 단순 암기는 아니라는 신호이기도 하지만, **순위표는 결과가 아니라 가설**로 다뤄야 한다는 결론은 그대로다. 그림: [experiment/figures/applicability_domain.png](../experiment/figures/applicability_domain.png), [experiment/figures/model_applicability.png](../experiment/figures/model_applicability.png).

### 학습 화합물 혼입

전체 ChEMBL을 스크리닝했고 학습 라벨도 거기서 나왔으니 당연한 결과다. JAK1 학습 집합에 있던 것 209개, JAK2 학습 집합에 있던 것 202개, 둘 중 하나라도 본 것 **236개(11.8%)**. 상위 100위 중 20개, **상위 10위 중 3개**다([experiment/screening_full/applicability_summary.json](../experiment/screening_full/applicability_summary.json)). 이들의 높은 점수는 **예측이 아니라 암기**이며, 신규 후보와 섞어서 "발굴했다"고 말하면 안 된다. [experiment/screening_full/final_candidates.csv](../experiment/screening_full/final_candidates.csv)의 `in_training` 열로 구분한다.

다만 검증 기회이기도 하다. 이 화합물들은 JAK1·JAK2 실측값이 있다. 양쪽 다 있는 175개로 순위 매기는 절차가 끊김 없이 동작하는지 확인했다: 실제로 JAK1 선택적(실측 차이 > 0) 174/175(99.4%), 실측 선택성 10배 이상 172/175(98.3%), 예측 선택성 ↔ 실측 선택성 상관 r=0.505, 선택성 MAE 0.343. **이건 독립적 검증이 아니다.** 모델이 이 화합물들의 라벨을 봤기 때문이다. 지문 생성 → 모델 → 차감 → 정렬로 이어지는 **절차가 끊긴 데 없이 동작한다**는 것까지만 말해준다([experiment/screening_full/applicability_summary.json](../experiment/screening_full/applicability_summary.json)).

### 구조 타당성

상위 6~10위를 차지한 다섯 개가 전부 같은 분자의 입체이성질체였다: 이황화 결합을 가진 고리형 뎁시펩타이드. ATP 경쟁적 키나아제 억제제의 모습이 아니다. Morgan 지문은 기본적으로 입체화학을 무시하므로 다섯 이성질체가 같은 예측값을 받았다(후보 2,000개 중 174개가 이렇게 다른 화합물과 예측값이 완전히 겹친다)([docs/admet_calibration.md](../docs/admet_calibration.md)).

키나아제 억제제답지 않은 구조의 비율(아마이드 4개 이상 / 12원 이상 거대고리 / 방향족 고리 없음):

| | 의심 비율 |
|---|---:|
| 승인 JAK 억제제 15종 | 6.7% |
| 후보 상위 100위 | **14.0%** |
| 후보 상위 500위 | 5.8% |
| 후보 2,000개 전체 | 4.8% |

**상위권에 몰려 있다.** 모델이 학습 분포에서 먼 분자에 높은 점수를 주는 외삽 오류가 정확히 순위표 맨 위에서 나타나고 있다([docs/admet_calibration.md](../docs/admet_calibration.md)).

### 종합

1. 236개는 이미 아는 화합물이다 — 발굴이 아니라 회수
2. 81%는 모델 적용 범위 밖이다 — 예측이 아니라 외삽
3. 상위 100위의 14%는 키나아제 억제제로 보기 어렵다

세 가지 모두 **도킹이 왜 필요한지**를 말한다. GNINA는 학습 데이터가 아니라 물리에 기반해 결합을 평가하므로, 리간드 기반 모델이 만든 이런 오류를 독립적으로 걸러낼 수 있는 유일한 단계다([docs/admet_calibration.md](../docs/admet_calibration.md)).

## 8. 도킹 — 재도킹 검증 먼저, 그다음 역할별 비교

### 수용체 준비

6N7A 체인 B를 썼다(2,355원자). KEV·물·글리세롤 제거, 인산화 타이로신 PTR1034/1035 유지, 대체 구조 1개만 남겼다. 체인 A가 missing residue 26개(851–864, 913–917, 946–950, 1094–1095)로 더 많이 결손돼 있어 B가 선택됐다. 이 중 결합 부위 근처 missing residue는 없다([experiment/receptor/6N7A_B_preparation.json](../experiment/receptor/6N7A_B_preparation.json), [docs/receptor_preparation.md](../docs/receptor_preparation.md)). 결정 리간드 KEV는 분리 저장했고(28원자 31결합, RDKit 검증 통과, C19H17ClN6O2, 396.84 Da), 수용체와 결정 구조 모두에서 제거했다([experiment/receptor/6N7A_B_KEV_reference.sdf](../experiment/receptor/6N7A_B_KEV_reference.sdf)). 도킹 상자: 중심 (12.985, 25.442, 21.448), 크기 16.25 × 18.55 × 13.21 Å. `--autobox_ligand`에 패딩 4.0 Å을 줬다([experiment/receptor/6N7A_B_preparation.json](../experiment/receptor/6N7A_B_preparation.json)).

### 도킹 대상과 대조군 구성

대조군이 들어간 도킹 대상 총 479개다([experiment/docking/docking_set_summary.json](../experiment/docking/docking_set_summary.json), [experiment/docking/docking_set.csv](../experiment/docking/docking_set.csv)).

| 역할 | 개수 | 왜 |
|---|---:|---|
| `positive_approved` | 9 | 시판 JAK 억제제. 안 나오면 설정이 틀린 것 |
| `positive_known` | 40 | 실측 선택성 확인된 것 |
| `negative_implausible` | 30 | 상위권의 펩타이드·거대고리. **도킹이 걸러내야 함** |
| `candidate` | 400 | 실제 제안 |

positive_approved는 아브로시티닙·바르시티닙·데우룩솔리티닙(phosphate)·필고티닙·필고티닙 말레이트·모멜로티닙·모멜로티닙 dihydrochloride monohydrate·룩솔리티닙 phosphate·업다시티닙 hemihydrate다([experiment/docking/docking_set.csv](../experiment/docking/docking_set.csv)). 리간드 3D 생성 기록은 [experiment/docking/docking_set_preparation.json](../experiment/docking/docking_set_preparation.json).

### **재도킹 검증 — 미실행**

KEV 재도킹으로 원래 결정 구조를 RMSD ≤ 2.0 Å로 재현하는 검증은 **아직 실행 중**이다([skill/evidence_map.md](../skill/evidence_map.md) 7절). 통과하지 못하면 6N77로 재시도하기로 계획돼 있다. 이 검증이 끝나기 전에는 후보·대조군의 도킹 점수를 읽을 수 없으므로, 이 보고서에는 도킹 점수표를 넣지 않는다.

### 후보 도킹 점수와 역할별 비교 — 미실행

479개 도킹(CNNaffinity·CNNscore·minimizedAffinity 분리 기록)과 역할별 비교(양성 대조군·음성 대조군이 각각 어떻게 나오는지)도 **아직 실행 중**이다([skill/evidence_map.md](../skill/evidence_map.md) 7절, [docs/progress.md](../docs/progress.md)). 실행 후 중요한 판독 기준: 음성 대조군(implausible)이 승인 약물만큼 점수를 받았다면 도킹이 걸러내지 못한 것이고, 그 결과도 그대로 보고한다. 도킹 점수와 실행 기록은 [experiment/docking/docking_set_scores.csv](../experiment/docking/docking_set_scores.csv), [experiment/docking/docking_set_docking_result.json](../experiment/docking/docking_set_docking_result.json)에 남는다.

## 9. 최종 후보 구조와 순위 근거

최종 후보는 **선택성 상위 2,000개**에서 ADMET 경고 2개 이하인 1,558개 중 상위권을 중심으로 구성했다. 순위 근거는 **예측 JAK1 활성 ≥ 7.0, 예측 JAK1 − 예측 JAK2 선택성, 용해도 통과, ADMET 경고 수**의 조합이다([experiment/screening_full/selectivity_shortlist.csv](../experiment/screening_full/selectivity_shortlist.csv), [experiment/screening_full/final_candidates.csv](../experiment/screening_full/final_candidates.csv)).

상위 5개 예시(정확한 수치는 CSV 기준, 예측값임을 명시):

| 순위 | CHEMBL ID | 예측 JAK1 | 예측 JAK2 | 선택성 | MW | logP |
|---:|---|---:|---:|---:|---:|---:|
| 1 | CHEMBL1231124 | 9.68 | 5.86 | 3.82 | 348.77 | 3.01 |
| 2 | CHEMBL3667472 | 9.36 | 5.95 | 3.41 | 459.54 | −0.05 |
| 3 | CHEMBL4062579 | 7.05 | 3.75 | 3.30 | 579.70 | 4.18 |
| 4 | CHEMBL5821896 | 9.96 | 6.68 | 3.28 | 399.44 | 1.44 |
| 5 | CHEMBL5829835 | 8.39 | 5.14 | 3.25 | 551.08 | 4.99 |

(값은 예측 pChEMBL이다. 측정된 결합력이 아니다.) 이 중 CHEMBL1231124·3667472·5821896은 `positive_known` 대조군으로도 들어가 있다([experiment/docking/docking_set.csv](../experiment/docking/docking_set.csv))—예측 선택성이 높은 화합물이 실제 도킹 대상에도 포함됐다는 뜻이다.

주의: 상위 6~10위는 앞서 7절에서 지적했듯 같은 분자의 입체이성질체 다섯 개(뎁시펩타이드, 이황화 결합)가 차지하고 있다. 이들은 키나아제 억제제답지 않은 구조이며, 도킹이 이 구조를 어떻게 평가하는지가 핵심 질문이다([docs/admet_calibration.md](../docs/admet_calibration.md)). 도킹 결과가 나오기 전에는 이들의 순위가 유지될지 걸러질지 말할 수 없다.

`in_training` 표시: 상위 10위 중 3개, 상위 100위 중 20개가 학습에 쓴 화합물이다([experiment/screening_full/applicability_summary.json](../experiment/screening_full/applicability_summary.json)). 신규 후보와 분리해서 읽어야 한다.

도킹 전까지의 후보 구조와 순위를 그림으로 보여주려면 후보 구조 그림이 필요한데, **현재 그 그림은 만들어져 있지 않다**([docs/progress.md](../docs/progress.md) 6단계 TODO). 이 보고서에는 넣지 않는다.

## 10. 한계와 다음 검증 단계

### 반드시 함께 써야 하는 한계 (측정된 사실)

1. **후보의 81%가 모델 적용 범위 밖이다.** 학습 화합물과의 최근접 Tanimoto 중앙값 0.268. 순위표는 결과가 아니라 가설이다([experiment/screening_full/applicability_summary.json](../experiment/screening_full/applicability_summary.json)).
2. **후보의 11.8%는 학습에 쓴 화합물이다.** 236개(209 JAK1, 202 JAK2). 발굴이 아니라 회수다. `in_training` 열로 구분한다([experiment/screening_full/applicability_summary.json](../experiment/screening_full/applicability_summary.json), [experiment/screening_full/final_candidates.csv](../experiment/screening_full/final_candidates.csv)).
3. **hERG와 ClinTox는 후보 선별에 쓸 수 없다.** 승인 JAK 억제제가 후보만큼, 혹은 더 많이 걸린다. 계열 특성이다([docs/admet_calibration.md](../docs/admet_calibration.md)). 후보 대 승인 약물 ADMET 경고율: [experiment/figures/admet_flags.png](../experiment/figures/admet_flags.png).

### 방법론 한계

- 모든 예측은 모델 추정값이며 실험 결합력이나 임상 효능이 아니다. 후보는 "결합할 것으로 예측된 화합물"이지 "치료제"가 아니다.
- ADMET 기준값(90 백분위)은 내가 고른 값이며 규제 기준이 아니다. 참조 집단은 DrugBank 승인 약물 전체라 적응증·투여 경로가 제각각이다([docs/admet_calibration.md](../docs/admet_calibration.md)).
- 선택성은 r=0.505로 noisy하다. 개별 활성 예측보다 본질적으로 불확실하다([experiment/screening_full/applicability_summary.json](../experiment/screening_full/applicability_summary.json)).
- Morgan 지문은 입체화학을 무시하므로 입체이성질체 174개가 같은 예측값을 받는다. 키나아제 억제제 구조 적합성 검사는 별도 규칙(아마이드·거대고리·방향족 고리 수)으로 보완했다([docs/admet_calibration.md](../docs/admet_calibration.md)).
- JAK2 모델은 지문 MLP만 써서 GNN과의 직접 비교가 없다. JAK2 GNN 결정적 재실행은 선택 사항이다([docs/progress.md](../docs/progress.md)).
- benchmark_admet_5core와 benchmark_gnina_5core는 **다른 PC에서 측정한 값**이다. 이 PC 실측과 섞어 쓰지 않았다([experiment/benchmark_admet_5core_metadata.json](../experiment/benchmark_admet_5core_metadata.json), [experiment/benchmark_gnina_5core_metadata.json](../experiment/benchmark_gnina_5core_metadata.json), [docs/benchmark_admet_5core.md](../docs/benchmark_admet_5core.md), [docs/benchmark_gnina_5core.md](../docs/benchmark_gnina_5core.md)).

### 다음 검증 단계

1. **Colab에서 `notebooks/gnina_docking_colab.ipynb` 실행.** 런타임을 T4 GPU로 바꾸고 위에서부터 실행한다. 저장소 clone만으로 입력이 다 갖춰지며, 재도킹 검증이 통과하지 못하면 노트북이 거기서 멈춘다([docs/progress.md](../docs/progress.md)).
2. 재도킹 RMSD ≤ 2.0 Å을 확인한다. 실패 시 6N77로 교차 확인한다.
3. 479개 도킹 결과에서 CNNaffinity·CNNscore·minimizedAffinity를 역할별로 비교한다. 음성 대조군이 승인 약물만큼 점수를 받았는지 확인한다.
4. 도킹 결과로 상위 후보 중 ATP 경쟁적 키나아제 억제제답게 결합하는 것을 다시 가려낸다. 특히 상위 6~10위 뎁시펩타이드의 도킹 평가가 핵심이다.
5. (선택) REINVENT4 등 생성 모델로 화학 공간 확장 여부를 결정한다. 소스는 있으나 CPU 비용이 미검증 상태다([docs/progress.md](../docs/progress.md)).

## 부록: 사용한 저장소 파일 목록 (이 보고서에서 인용한 것만)

- [docs/target_selection.md](../docs/target_selection.md) — 질병·타겟·안티타겟·PDB 선정 근거
- [experiment/run_environment.json](../experiment/run_environment.json) — 이 PC 자원 실측
- [docs/benchmark_admet_5core.md](../docs/benchmark_admet_5core.md), [experiment/benchmark_admet_5core_metadata.json](../experiment/benchmark_admet_5core_metadata.json) — ADMET-AI 처리량(다른 PC)
- [docs/benchmark_gnina_5core.md](../docs/benchmark_gnina_5core.md), [experiment/benchmark_gnina_5core_metadata.json](../experiment/benchmark_gnina_5core_metadata.json) — GNINA 단일 리간드 시간(다른 PC)
- [experiment/inputs_manifest.csv](../experiment/inputs_manifest.csv) — 입력 라이브러리 출처·SHA-256
- [experiment/screening_full/full_library_summary.json](../experiment/screening_full/full_library_summary.json) — 전체 290만 개 스크리닝 결과
- [experiment/filtering_summary.csv](../experiment/filtering_summary.csv) — 단계별 제외 사유
- [experiment/screening/counts.json](../experiment/screening/counts.json), [experiment/screening/audit.csv](../experiment/screening/audit.csv), [experiment/screening/representatives.csv](../experiment/screening/representatives.csv) — 표본 512개 검산
- [experiment/screening/solubility_metrics.json](../experiment/screening/solubility_metrics.json) — 용해도 회귀 성능
- [experiment/activity_data/JAK1_activities.csv](../experiment/activity_data/JAK1_activities.csv) — JAK1 학습 데이터
- [experiment/activity_data/JAK2_activities.csv](../experiment/activity_data/JAK2_activities.csv) — JAK2 학습 데이터
- [experiment/activity_model/JAK1_model_summary.json](../experiment/activity_model/JAK1_model_summary.json) — JAK1 모델 성능·분할·재현성
- [experiment/activity_model/JAK2_model_summary.json](../experiment/activity_model/JAK2_model_summary.json) — JAK2 모델 성능·분할
- [experiment/activity_model/JAK1_test_predictions.csv](../experiment/activity_model/JAK1_test_predictions.csv) — 예측 대 실측
- [experiment/screening_full/selectivity_summary.json](../experiment/screening_full/selectivity_summary.json) — 선택성 점수 요약
- [experiment/screening_full/selectivity_shortlist.csv](../experiment/screening_full/selectivity_shortlist.csv) — 후보 2,000개 예측값
- [experiment/screening_full/final_candidates.csv](../experiment/screening_full/final_candidates.csv) — 후보별 적용 범위·혼입(`in_training`, `nearest_training_tanimoto`)
- [experiment/screening_full/admet_summary.json](../experiment/screening_full/admet_summary.json) — ADMET 예측 요약
- [experiment/screening_full/admet_predictions.csv](../experiment/screening_full/admet_predictions.csv) — ADMET 예측값
- [experiment/screening_full/approved_jak1_drugs.csv](../experiment/screening_full/approved_jak1_drugs.csv) — 승인 약물 참조 집합
- [experiment/screening_full/admet_reference/admet_summary.json](../experiment/screening_full/admet_reference/admet_summary.json) — 승인 약물 ADMET 요약
- [docs/admet_calibration.md](../docs/admet_calibration.md) — 기준값 보정 근거, 적용 범위·혼입
- [experiment/receptor/6N7A_B_preparation.json](../experiment/receptor/6N7A_B_preparation.json) — 수용체 준비 기록
- [experiment/receptor/6N7A_B_receptor.pdb](../experiment/receptor/6N7A_B_receptor.pdb) — 수용체 파일
- [experiment/receptor/6N7A_B_KEV_reference.sdf](../experiment/receptor/6N7A_B_KEV_reference.sdf) — 결정 리간드 파일
- [experiment/docking/docking_set_summary.json](../experiment/docking/docking_set_summary.json) — 도킹 대상 구성 요약
- [experiment/docking/docking_set.csv](../experiment/docking/docking_set.csv) — 도킹 대상과 대조군 목록
- [experiment/docking/docking_set_preparation.json](../experiment/docking/docking_set_preparation.json) — 리간드 3D 생성 기록
- [skill/evidence_map.md](../skill/evidence_map.md) — 도킹 상태(실행 중)
- [docs/progress.md](../docs/progress.md) — 전체 진행 상황

그림: [experiment/figures/screening_funnel.png](../experiment/figures/screening_funnel.png), [experiment/figures/property_distributions.png](../experiment/figures/property_distributions.png), [experiment/figures/activity_parity.png](../experiment/figures/activity_parity.png), [experiment/figures/model_cost.png](../experiment/figures/model_cost.png), [experiment/figures/model_applicability.png](../experiment/figures/model_applicability.png), [experiment/figures/selectivity_distribution.png](../experiment/figures/selectivity_distribution.png), [experiment/figures/admet_flags.png](../experiment/figures/admet_flags.png), [experiment/figures/applicability_domain.png](../experiment/figures/applicability_domain.png).

도킹 결과 그림은 **아직 없으므로 넣지 않는다**([docs/progress.md](../docs/progress.md)).
