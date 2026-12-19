# 증거 연결표

보고서의 모든 주장은 이 표를 통해 저장소의 파일로 되짚을 수 있어야 합니다.
`상태`가 **실행 중**이거나 **미실행**인 항목은 결과가 있는 것처럼 쓰지 않습니다.

경로는 모두 저장소 루트 기준 전체 경로입니다. 줄여 쓰면 사람은 알아봐도
Solar Pro4는 파일을 못 찾습니다. 아래 명령으로 기계 검사할 수 있습니다.

```
python -I scripts/13_check_skill_references.py
```

## 1. 질병·타겟·구조

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 질병·하위유형·타겟 선정 근거 | `docs/target_selection.md` | 완료 |
| 타겟 후보 비교 (JAK1 / JAK2 / TYK2) | `experiment/target_audit/target_candidates.csv`, `experiment/target_audit/target_comparison_JAK1_vs_JAK2.csv`, `experiment/target_audit/target_comparison_TYK2_vs_JAK1.csv` | 완료 |
| 안티타겟 공통 화합물 수 | `experiment/target_audit/target_comparison_JAK1_vs_JAK2_overlap.json` | 완료 |
| ChEMBL 활성 데이터 수 검산 | `experiment/chembl_activity_count_audit.csv` | 완료 |
| PDB 구조 선정 (6N7A) | `experiment/rcsb_top5_structure_audit.csv`, `experiment/target_audit/JAK1_receptor_candidates.csv` | 완료 |
| 수집 출처·시각 기록 | `experiment/target_audit/provenance.json`, `experiment/target_audit/JAK1_receptor_provenance.json` | 완료 |

## 2. 계산 자원과 모델 선택

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 이 PC의 자원 실측 (CPU·RAM·GPU 유무) | `experiment/run_environment.json` | 완료 |
| ADMET-AI 처리량 (다른 PC 기록) | `experiment/benchmark_admet_5core_metadata.json`, `docs/benchmark_admet_5core.md` | 완료 |
| GNINA 단일 리간드 시간 (다른 PC 기록) | `experiment/benchmark_gnina_5core_metadata.json`, `docs/benchmark_gnina_5core.md` | 완료 |
| 모델 비용 대비 성능 | `experiment/figures/model_cost.png` | 완료 |

> 벤치마크 두 건은 **다른 PC에서 측정한 값**입니다. 이 PC 실측과 섞어 쓰지 않습니다.

## 3. 라이브러리 스크리닝

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 입력 라이브러리 출처와 SHA-256 | `experiment/inputs_manifest.csv` | 완료 |
| 표본 512개 파이프라인 검산 | `experiment/screening/counts.json`, `experiment/screening/audit.csv`, `experiment/screening/representatives.csv` | 완료 |
| 단계별 제외 사유 | `experiment/filtering_summary.csv` | 완료 |
| **전체 290만 개 스크리닝** | `experiment/screening_full/full_library_summary.json` | 완료 |
| 후보 수 변화 (깔때기) | `experiment/figures/screening_funnel.png` | 완료 |
| 물성 분포 | `experiment/figures/property_distributions.png`, `experiment/screening_full/property_histograms.json` | 완료 |

## 4. 예측 모델

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 용해도 회귀 성능 | `experiment/screening/solubility_metrics.json`, `experiment/screening/solubility.csv` | 완료 |
| 활성 학습 데이터 (JAK1·JAK2) | `experiment/activity_data/JAK1_activities.csv`, `experiment/activity_data/JAK2_activities.csv`, `experiment/activity_data/JAK1_summary.json`, `experiment/activity_data/JAK2_summary.json` | 완료 |
| 활성 모델 성능·분할·재현성 | `experiment/activity_model/JAK1_model_summary.json`, `experiment/activity_model/JAK2_model_summary.json` | 완료 |
> **`selected_model` 을 "스크리닝이 쓴 모델"로 읽지 마십시오.**
> `experiment/activity_model/JAK1_model_summary.json` 과
> `experiment/activity_model/JAK2_model_summary.json` 의 `selected_model` 은
> **검증 RMSE 기준으로 어느 쪽이 이겼는가**이고, 두 타겟 모두 GNN 입니다.
> 스크리닝은 그와 무관하게 **두 타겟 모두 지문 MLP** 로 돌았습니다.
> `scripts/09_score_selectivity.py` 가 `<타겟>_morgan_fp_mlp.pt` 를
> 이름으로 지정해 읽습니다. 선택성이 두 예측의 차이라 아키텍처가 같아야
> 하기 때문입니다. "GNN 을 골라서 썼다"고 쓰면 사실이 아닙니다.

| 예측 대 실측 산점도 | `experiment/activity_model/JAK1_test_predictions.csv`, `experiment/figures/activity_parity.png` | 완료 |
| 선택성 점수 (JAK1 − JAK2) | `experiment/screening_full/selectivity_summary.json`, `experiment/screening_full/selectivity_shortlist.csv` | 완료 |
| 선택성 분포 | `experiment/figures/selectivity_distribution.png` | 완료 |
| 모델 적용 범위 | `experiment/figures/model_applicability.png` | 완료 |

## 5. ADMET

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| ADMET 예측값 (후보 2,000개) | `experiment/screening_full/admet_predictions.csv`, `experiment/screening_full/admet_summary.json` | 완료 |
| **기준값 보정 근거** | `docs/admet_calibration.md` | 완료 |
| 승인 약물 참조 집합 | `experiment/screening_full/approved_jak1_drugs.csv`, `experiment/screening_full/admet_reference/admet_summary.json` | 완료 |
| 후보 대 승인 약물 경고율 | `experiment/figures/admet_flags.png` | 완료 |

> hERG와 ClinTox는 승인 JAK 억제제가 후보만큼, 혹은 더 많이 걸립니다.
> **후보 선별 근거로 쓰지 않습니다.** 근거는 `docs/admet_calibration.md`.

## 6. 순위표 신뢰도

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 적용 범위 (학습 집합과의 유사도) | `experiment/screening_full/applicability_summary.json`, `experiment/figures/applicability_domain.png` | 완료 |
| 학습 화합물 혼입 비율 | `experiment/screening_full/applicability_summary.json` | 완료 |
| 실측값 대비 절차 검증 | `experiment/screening_full/applicability_summary.json` | 완료 |
| 후보별 적용 범위·혼입 표시 | `experiment/screening_full/final_candidates.csv` (`in_training`, `nearest_training_tanimoto`) | 완료 |

> 후보의 81%가 학습 범위 밖입니다. 순위표는 **결과가 아니라 가설**로 서술합니다.

## 7. 도킹

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 수용체 준비 결정 | `docs/receptor_preparation.md`, `experiment/receptor/6N7A_B_preparation.json` | 완료 |
| 수용체·결정 리간드 파일 | `experiment/receptor/6N7A_B_receptor.pdb`, `experiment/receptor/6N7A_B_KEV_reference.sdf` | 완료 |
| 도킹 대상과 대조군 구성 | `experiment/docking/docking_set.csv`, `experiment/docking/docking_set_summary.json` | 완료 |
| 리간드 3D 생성 기록 | `experiment/docking/docking_set_preparation.json` | 완료 |
| **재도킹 검증 (RMSD)** | `experiment/docking/redock_KEV_result.json` | 완료 |
| 네 점수 중 무엇을 읽을지 | `experiment/docking/score_comparison.json`, `experiment/docking/score_choice_bootstrap.json`| 완료 |
| 분자별 도킹 점수 479개 | `experiment/docking/docking_scores_partial.csv` | 완료 |
| 역할별 집계 | `experiment/docking/docking_partial_summary.json` | 완료 |
| **도킹으로 다시 매긴 후보 순위** | `experiment/docking/candidates_ranked_by_docking.csv`, `experiment/docking/docking_rank_summary.json` | 완료 |
| **역할별 점수 비교 그림** | `experiment/figures/docking_roles.png` | 완료 |
| **모델 순위 대 도킹 점수 그림** | `experiment/figures/rank_vs_docking.png` | 완료 |
| 최종 후보 구조 그림 | `experiment/figures/top_candidates.png` | 완료 |

> 도킹 점수는 **역할별로 비교**합니다.
> `experiment/docking/docking_set.csv` 의 `role` 열이
> `positive_approved` / `positive_known` / `negative_implausible` / `candidate`
> 입니다. 음성 대조군이 승인 약물만큼 점수를 받았다면 도킹이 걸러내지
> 못한 것이고, 그 사실을 그대로 씁니다.
>
> **도킹은 479개 전부 끝났습니다**(대조군 79 · 후보 400).
> `experiment/docking/docking_partial_summary.json` 의 `by_role` 이 역할마다 `planned` 중
> `docked` 가 몇 개인지 말합니다. 그 수를 그대로 쓰십시오. 파일 이름에
> `partial` 이 남아 있는 것은 부분 실행 중에 만든 이름이기 때문이고,
> 내용은 전체입니다.
>
> **후보 순위는 두 가지가 따로 있습니다.** 리간드 모델 순위(`final_rank`)와
> 도킹 순위(`docking_rank`)이고, `experiment/docking/docking_rank_summary.json` 의
> `rank_agreement_spearman` 이 +0.019 로 둘은 사실상 무관합니다. 둘을
> 평균 내거나 하나로 합친 점수를 만들지 마십시오. 단위가 다릅니다.

## 8. 화학 공간 확장 (REINVENT4)

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 생성 개수·유효율·중복·Ro5 통과 | `experiment/reinvent/generation_summary.json` | 완료 |
| 라이브러리와 겹치는 구조 1개 | `experiment/reinvent/generation_summary.json` | 완료 |
| 생성 분자 원본 SMILES | `experiment/reinvent/generated_raw.csv` | 완료 |
| 재평가에 넣은 후보 4,477개 | `experiment/reinvent/generated_candidates.csv` | 완료 |
| 예측 JAK1 ≥ 7.0 통과 45개 | `experiment/reinvent/selectivity_summary.json`, `experiment/reinvent/selectivity_shortlist.csv` | 완료 |
| 적용 범위 밖 93.3% | `experiment/reinvent/final_candidates.csv` | 완료 |
| 라이브러리와의 비교 수치 | `experiment/reinvent/comparison_summary.json` | 완료 |
| 비교 그림 | `experiment/figures/reinvent_comparison.png` | 완료 |
| 생성 분자 검사 스크립트 | `scripts/25_evaluate_generated.py` | 완료 |
| 비교 그림 생성 스크립트 | `scripts/26_figure_generated.py` | 완료 |
| 실행 환경·prior 출처·막혔던 이유 | `docs/reinvent_run.md` | 완료 |
| 씨앗 분자 4개 | `experiment/reinvent/mol2mol/seeds.smi` | 완료 |
| Mol2Mol 생성 원본·씨앗별 Tanimoto | `experiment/reinvent/mol2mol/generated_raw.csv` | 완료 |
| Mol2Mol 유효 1,647 · Ro5 1,424 · 뼈대 363 | `experiment/reinvent/mol2mol/generation_summary.json` | 완료 |
| Mol2Mol 통과 1,077 (75.6%) | `experiment/reinvent/mol2mol/selectivity_summary.json`, `experiment/reinvent/mol2mol/selectivity_shortlist.csv` | 완료 |
| Mol2Mol 적용 범위 밖 27.4% | `experiment/reinvent/mol2mol/final_candidates.csv`, `experiment/reinvent/mol2mol/applicability_summary.json` | 완료 |
| 두 방식 + 라이브러리 비교 | `experiment/reinvent/comparison_summary.json` | 완료 |
| 강화학습 모드 | — | **미실행** (보상 모델이 적용 범위 밖이라 보류) |

## 9. 재현

| 보고서 주장 | 근거 파일 | 상태 |
|---|---|---|
| 전체 진행 상황 | `docs/progress.md` | 완료 |
| 환경 구성 | `docs/environment_setup.md` | 완료 |
| Colab 도킹 실행 | `notebooks/docking_colab.ipynb` | 완료 |
| Colab 설치·실행 스크립트 | `scripts/18_colab_setup.sh` | 완료 |
| 끊겨도 이어지는 묶음 도킹 | `scripts/17_dock_in_chunks.py` | 완료 |
| Skill 참조 무결성 | `scripts/13_check_skill_references.py` | 완료 |
