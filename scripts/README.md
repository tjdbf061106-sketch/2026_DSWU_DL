# 실행 스크립트

파이썬 34개와 셸·PowerShell 각 1개입니다. 번호가 붙은 것은 **실행 순서**이고,
번호 없는 것은 조사·점검용입니다. 모두 `python -I scripts/XX_....py --help` 로
인수와 기본값을 볼 수 있습니다. **설정 파일은 쓰지 않습니다** — 임계값·시드는
argparse 기본값이고, 실제로 쓴 값은 산출물 옆 `*_summary.json` 에 기록됩니다
([`configs/README.md`](../configs/README.md)).

## 스크리닝과 모델

| | |
|---|---|
| `01_screen_library.py` | 512개 표본으로 파이프라인 검산 (Ro5, 골격 대표) |
| `02_train_predict_solubility.py` | ESOL 용해도 기준선 — 수업 예제 재현용 |
| `03_train_activity_model.py` | JAK1·JAK2 활성 모델 (지문 MLP · 메시지 전달 GNN) |
| `07_screen_full_library.py` | ChEMBL 290만 행 전수 스크리닝 (16샤드 병렬) |
| `09_score_selectivity.py` | 예측 JAK1 − 예측 JAK2 로 후보 선별 |
| `10_predict_admet.py` | ADMET-AI 예측과 승인 약물 백분위 보정 |
| `11_applicability_domain.py` | 적용 범위와 학습 화합물 혼입 검사 |

## 도킹

| | |
|---|---|
| `04_prepare_receptor.py` | 6N7A 체인 B 정리, 탐색 상자 결정 |
| `05_prepare_ligands.py` | 3D 구조 생성 |
| `06_dock_gnina.py` | GNINA 실행 (Docker 경로 — 이 PC에서는 미사용) |
| `12_build_docking_set.py` | 대조군 포함 479개 도킹 대상 구성 |
| `17_dock_in_chunks.py` | 묶음 단위 도킹. 끊겨도 이어서 실행 |
| `18_colab_setup.sh` · `19_resolve_cuda_libs.py` · `21_check_gpu.py` | Colab 환경 준비와 **GPU 실사용 시간 측정** |
| `14_read_docking_poses.py` · `20_compare_docking_scores.py` · `24_compare_top_two_scores.py` | 포즈 읽기, 네 점수 비교, 1·2위 차이의 부트스트랩 |
| `22_rank_with_docking.py` | 리간드 순위와 도킹 순위 교차 |

## 화학 공간 확장

| | |
|---|---|
| `25_evaluate_generated.py` | REINVENT4 생성 분자를 같은 필터에 통과시킴 |
| `26_figure_generated.py` | 라이브러리 · de novo · Mol2Mol 세 집단 비교 그림 |

REINVENT4 자체의 실행 환경과 명령은 [`docs/reinvent_run.md`](../docs/reinvent_run.md)에 있습니다.

## 그림과 보고서

| | |
|---|---|
| `08_make_figures.py` | 보고서 그림 11개 |
| `23_summarize_property_histograms.py` | 205MB 원본 없이도 그림이 그려지도록 막대 높이만 추출 |
| `16_build_report.py` | `final_report.md` → `final_report.docx`. **11pt와 20쪽 상한을 여기서 강제** |
| `13_check_skill_references.py` | Skill 이 가리키는 경로가 전부 실재하는지 확인 |
| `15_check_notebook.py` | Colab 노트북의 문법 오류·중복 셀 검사 |

## 번호 없는 것 — 조사와 점검

`audit_target_candidates.py` · `audit_chembl_activity_counts.py` ·
`audit_rcsb_top5_structures.py` · `audit_receptor_structures.py` ·
`compare_targets.py` · `fetch_target_activities.py` 는 타겟을 고를 때 쓴 조회
스크립트입니다. `benchmark_admet_5core.py` · `benchmark_gnina_5core.py` 는 **다른
PC**에서 잰 속도 측정이고, `check_environment.py` 는 이 PC의 자원을 재서
`experiment/run_environment.json` 에 씁니다. `setup_env.ps1` 은 가상환경을 만듭니다.
