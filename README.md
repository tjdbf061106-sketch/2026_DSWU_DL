# AI 기반 Virtual Screening 기말 프로젝트

> | 찾는 것 | 파일 |
> |---|---|
> | **최종 보고서 (제출물)** | **[report/final_report.docx](report/final_report.docx)** — 20쪽, 본문 11pt |
> | 그 원본 마크다운 | [report/final_report.md](report/final_report.md) |
> | 보고서를 쓰는 Skill | [skill/SKILL.md](skill/SKILL.md) — 실행 모델과 reasoning 이 맨 위에 적혀 있습니다 |
> | 쓰기 전 검산 Skill | [skill/screening-report/SKILL.md](skill/screening-report/SKILL.md) — 숫자가 저장소 안에서 맞는지 보는 관문입니다 |
> | 어느 단계가 끝났는지 | [docs/progress.md](docs/progress.md) |
> | 이 PC의 실측 자원 | [docs/environment_setup.md](docs/environment_setup.md) |
>
> [docs/final_project_preparation.md](docs/final_project_preparation.md) 는 2026-11-23
> 시점의 준비 기록이고 **현재 상태가 아닙니다.** 수업 예제 결과는 실제 결과와
> 분리돼 있습니다([reference/teacher_example/](reference/teacher_example/README.md)).

딥러닝/AI 모델로 **류마티스 관절염 JAK1** 억제 후보를 가상 스크리닝한 기말 프로젝트 저장소입니다. ChEMBL 화합물을 활성 예측·ADMET·GNINA 도킹으로 좁혔고, 최종 보고서는 Solar Pro4가 `skill/`의 지침과 `experiment/`의 증거 파일을 읽어 작성합니다.

> **스크리닝부터 도킹까지 실행을 마쳤습니다.** 단계별 진행과 측정 기록은 [docs/progress.md](docs/progress.md)에 있습니다. 모든 수치는 예측값이며 실험·임상 검증 결과가 아닙니다.

## 프로젝트 목적

- ChEMBL에서 확보한 화합물을 정리하고 AI 기반 활성 예측, 물성 및 ADMET 예측, GNINA 도킹으로 후보를 좁혔습니다.
- 각 단계의 입력, 설정, 모델 버전, 원본 결과 및 탈락 기준을 보존합니다.
- 최종 보고서는 **Solar Pro4**가 작성하며, 본문 11pt·최대 20페이지 규격을 지킵니다 (Word 실측 20쪽).
- 모델 예측은 실험적 약효나 임상 효능의 확정값이 아님을 명확히 합니다.

## 제출 구조

```text
.
├── experiment/    # 실제 실행의 입력 목록, 결과 CSV, 도표, 메타데이터  ← 필수
├── skill/         # Solar Pro4 보고서 생성 지침과 증거 연결표          ← 필수
├── report/        # 최종 DOCX와 그 원본 마크다운                      ← 필수
├── docs/          # 요구사항, 결정 기록, 타겟 후보 감사(target_selection_audit/)
├── scripts/       # 전처리·예측·통합·시각화 실행 코드 (34개)
├── notebooks/     # Colab 도킹 노트북 (CUDA 없는 PC를 대신한 실행 경로)
├── reference/     # 수업 예제와 실제 결과를 분리해 설명하는 기록
├── configs/       # 설정 템플릿 — 이 프로젝트는 쓰지 않았습니다(configs/README.md)
├── .opencode/     # opencode 가 Skill 을 찾는 위치 (skill/ 의 사본)
├── opencode.json  # Solar Pro4 게이트웨이·모델 설정 (키는 환경변수)
├── .gitignore
├── README.md
└── requirements*.txt
```

`experiment/`, `skill/`, `report/`는 과제의 필수 제출 폴더입니다. 각 역할과 산출물은 [docs/project_requirements.md](docs/project_requirements.md)에 정리했습니다.

## 실행한 파이프라인

```mermaid
flowchart TB
    accTitle: Virtual Screening Analysis Pipeline
    accDescr: Candidate compounds are curated, evaluated with selected prediction models, and narrowed into an evidence-backed ranking for a Solar Pro4 final report.

    candidate_input([📥 화합물 library]) --> preflight[⚙️ 구조 정리·검증]
    preflight --> activity_model[🧠 타겟 활성 예측]
    activity_model --> admet_model[🧠 물성·ADMET 예측]
    admet_model --> docking_check{🔍 GNINA 도킹 필요?}
    docking_check -->|선택| docking_model[🧠 GNINA 도킹·점수]
    docking_check -->|생략| evidence_store[(💾 실제 결과·설정 보존)]
    docking_model --> evidence_store
    evidence_store --> ranking[📋 후보 순위·선정 근거]
    ranking --> report_model[🧠 Solar Pro4 보고서 작성]
    report_model --> report_check{🔍 증거 파일 충분?}
    report_check -->|충분| final_report([✅ 최종 DOCX 또는 PDF])
    report_check -->|누락| missing_evidence[⚠️ 미실행·누락 기록]

    classDef process fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a5f
    classDef decision fill:#fef9c3,stroke:#ca8a04,stroke-width:2px,color:#713f12
    classDef storage fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#3b0764
    classDef success fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
    classDef danger fill:#fee2e2,stroke:#dc2626,stroke-width:2px,color:#7f1d1d

    class preflight,activity_model,admet_model,docking_model,ranking,report_model process
    class docking_check,report_check decision
    class evidence_store storage
    class candidate_input,final_report success
    class missing_evidence danger
```

모든 단계를 반드시 수행할 필요는 없습니다. 선택하지 않은 단계와 그 이유, 실행 실패와 한계도 `experiment/` 및 보고서에 남겼습니다. 선택 단계였던 도킹과 REINVENT4 화학 공간 확장은 **둘 다 실행했습니다.** REINVENT4 의 강화학습 모드만 돌리지 않았고, 그 이유는 [docs/reinvent_run.md](docs/reinvent_run.md)에 있습니다.

## 실행 결과

| 단계 | 남은 수 |
|---|---:|
| 입력 (ChEMBL 37) | 2,897,819 |
| Ro5 통과 | 2,502,039 |
| 골격 대표 | 1,050,446 |
| 예측 JAK1 ≥ 7.0 + 선택성 순 → 최종 후보 | 2,000 |
| GNINA 도킹 (대조군 79 + 후보 400) | 479 |
| 리간드 모델과 도킹을 **모두** 통과 | 4 |

REINVENT4 는 두 방식으로 돌렸습니다. 목표를 모르는 de novo 는 5,000개 중 45개(1.01%)만 예측 JAK1 ≥ 7.0 을 넘겼고 그 93.3%가 모델 적용 범위 밖이었습니다. 도킹까지 통과한 네 화합물을 씨앗으로 쓴 Mol2Mol 은 1,424개 중 **1,077개(75.6%)** 가 넘었고 적용 범위 밖은 27.4%였습니다.

최종 후보 2,000개 중 236개(11.8%)는 학습에 쓴 화합물이고 81%는 모델 적용 범위 밖입니다. 도킹은 대조군을 갈랐지만(AUC 0.911) 리간드 모델 순위와의 상관은 +0.019로 사실상 무관했습니다. 따라서 순위표는 결과가 아니라 **가설**입니다. 근거와 한계는 [report/final_report.md](report/final_report.md) 7·9·10장에 있습니다.

## 주요 산출물

| 경로 | 내용 |
|---|---|
| `experiment/inputs_manifest.csv` | 원본 데이터 출처·버전·검색 조건·SHA-256 |
| `experiment/filtering_summary.csv` | 각 필터 전후의 후보 수와 탈락 기준 |
| `experiment/screening_full/final_candidates.csv` | 최종 후보 2,000개와 예측값 |
| `experiment/screening_full/admet_predictions.csv` | ADMET-AI 1.4.0 예측 (보정 기준은 [docs/admet_calibration.md](docs/admet_calibration.md)) |
| `experiment/screening_full/applicability_summary.json` | 적용 범위·학습 화합물 혼입 집계 |
| `experiment/activity_model/` | JAK1·JAK2 활성 모델 요약과 성능 |
| `experiment/docking/docking_scores_partial.csv` | 도킹 479개의 네 가지 점수 |
| `experiment/docking/redock_KEV_result.json` | 재도킹 검증 (RMSD 0.316 Å 통과) |
| `experiment/docking/candidates_ranked_by_docking.csv` | CNNscore 기준 후보 재정렬 |
| `experiment/reinvent/` | 생성 분자와 같은 기준으로 재평가한 결과 |
| `experiment/figures/` | Matplotlib 그림 12개 (보고서에 11개 삽입) |
| `experiment/run_environment.json` | 이 PC의 실측 자원 (CPU 8논리/4물리, RAM 7.72GB, CUDA 없음, Docker 없음) |

벤치마크 두 건([ADMET-AI 5코어](docs/benchmark_admet_5core.md), [GNINA 단일 리간드](docs/benchmark_gnina_5core.md))은 **다른 PC**에서 측정한 속도값이며 후보 선별 결과가 아닙니다. 도킹은 CUDA가 없는 이 PC 대신 **Colab T4/CPU**에서 16.5시간에 걸쳐 돌렸습니다([notebooks/docking_colab.ipynb](notebooks/docking_colab.ipynb)).

## 재현 순서

1. `powershell -ExecutionPolicy Bypass -File scripts\setup_env.ps1`로 환경을 만들고 `scripts/check_environment.py`로 자원을 확인합니다.
2. `scripts/07_screen_full_library.py` → `09_score_selectivity.py` → `10_predict_admet.py` → `11_applicability_domain.py`로 후보를 좁힙니다. 활성 모델은 `03_train_activity_model.py`입니다.
3. 도킹은 `04_prepare_receptor.py` → `12_build_docking_set.py` → `17_dock_in_chunks.py` 순이며, Colab 노트북이 이 순서를 그대로 실행합니다. `21_check_gpu.py`가 GPU 실사용을 시간으로 재고, 통과해야 도킹이 시작됩니다.
4. `20_compare_docking_scores.py`, `22_rank_with_docking.py`, `08_make_figures.py`로 집계와 그림을 만듭니다.
5. 화학 공간 확장은 `25_evaluate_generated.py` → `09_score_selectivity.py` → `11_applicability_domain.py` → `26_figure_generated.py` 순입니다. REINVENT4 실행 환경은 [docs/reinvent_run.md](docs/reinvent_run.md)에 있습니다.
6. `skill/SKILL.md`를 **`solar-pro4`** 에 주어(`reasoning_effort` **`max`**) `report/final_report.md`를 쓰게 한 뒤, `scripts/16_build_report.py`로 DOCX를 만듭니다. 11pt와 쪽수 상한은 이 스크립트가 맡습니다. 모델·reasoning 지정 근거는 `skill/SKILL.md`의 "실행 설정"에 있고, `solar-mini-4.5`는 검증한 게이트웨이에 없어 쓰지 않습니다.
7. `scripts/13_check_skill_references.py`로 Skill이 가리키는 파일이 모두 있는지 확인합니다.

제출 커밋 `c8a6b47` 을 새 폴더에 clone해 4·5·7번과 보고서 변환을 다시 돌렸습니다. 그림 11개가 바이트까지 같고, 보고서는 20쪽·표 20·그림 11에 본문 글자가 sha256까지 같으며, 생성 분자 재평가도 de novo 45개·Mol2Mol 1,077개로 같습니다. clone에서 달라지는 것은 DOCX 바이너리와 요약 JSON의 시각·실행시간 네 줄뿐입니다(2026-12-20). 검사별 결과는 [docs/progress.md](docs/progress.md)에 있습니다.

활성 모델 가중치 4개(11 MB)는 저장소에 넣어 두었으므로 clone 직후 바로 채점할 수 있습니다. 저장소에 **없는** 것은 용량 때문에 제외한 `data/`(205 MB)뿐이고, 그래서 5번의 신규성 비교만 clone에서 건너뜁니다. 스크립트가 그 사실을 출력으로 알려 줍니다.

## 제출 전 확인

- [x] 질병·타겟 단백질·PDB 구조와 선정 이유가 기록되어 있다 ([docs/target_selection.md](docs/target_selection.md), [docs/receptor_preparation.md](docs/receptor_preparation.md)).
- [x] 원자료와 전처리 규칙, 모델 버전, 시드, 필터 기준을 재현할 수 있다.
- [x] 후보 축소 과정의 실제 결과와 그림·표가 `experiment/`에 있다.
- [x] `skill/`만 읽고도 Solar Pro4가 증거 파일을 찾아 보고서를 작성할 수 있다 (Solar Pro 4로 2회 재검증, [docs/progress.md](docs/progress.md)).
- [x] 최종 보고서는 11pt 본문, 20페이지 이하이며 예측과 실험적 사실을 구분한다 (Word 실측 **20쪽**, 표 글자 크기 방침은 [report/README.md](report/README.md)).

## 보안 및 대용량 파일

API 키, 토큰, 모델 가중치, 원본 대용량 라이브러리, 도킹 중간 산출물은 커밋하지 않습니다. 재현에 필요한 출처·버전·다운로드 방법·파일 해시는 문서와 메타데이터에 기록합니다.
