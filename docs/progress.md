# 진행 상황 체크리스트

파이프라인 PDF 3장의 6단계 순서를 기준으로 한다. 상태는 저장소 파일로 확인한다.
마지막 갱신: 2026-12-16

---

## 1단계 · 준비 (PDF 장 4–5) — ✅ 완료

- [x] 제출 3개 폴더 확인 (`experiment/`, `skill/`, `report/`)
- [x] GitHub 저장소 연결 (`main`, 푸시 확인)
- [x] Python 가상환경 + RDKit·pandas·scikit-learn·matplotlib 설치
- [x] 입력 데이터 확보 및 SHA-256 기록 (`experiment/inputs_manifest.csv`)
- [x] 계산 자원 실측 (`experiment/run_environment.json`)
      — CPU 8코어 / RAM 7.72GB / **CUDA 없음** / **Docker 없음**
- [x] 파이프라인 재현 검증 — 교수님 예제값(442개, 앞 3개 ID) 일치 확인

## 2단계 · 타겟·구조 (PDF 장 6–7) — ✅ 완료

- [x] 질병 선정 — **류마티스 관절염** (MONDO_0008383)
- [x] 하위유형 구체화 — 중등도–중증 활동성, csDMARD 불충분 반응
- [x] 타겟 단백질 선정 — **JAK1** (P23458 / CHEMBL2835), 조절 방향 **억제**
- [x] 안티타겟 선정 — **JAK2** (CHEMBL2971), 공통 화합물 8,278개
- [x] PDB 구조 선정 — **6N7A** (1.33Å, 야생형, JH1 도메인, 리간드 KEV 397Da)
- [x] 백업 구조 확보 — 6N77
- [x] 근거 기록 — `docs/target_selection.md`

## 3단계 · 후보 거르기 (PDF 장 8–12) — ✅ 완료

- [x] ChEMBL 전체 행 수 확인 — 2,897,819
- [x] 512 표본 Ro5 + scaffold 실행 — 453 통과 → 442 골격 → 449 대표
- [x] 단계별 수·제외 사유 기록 — `experiment/filtering_summary.csv`
- [x] **전체 290만 개 스크리닝 완료** — 병렬 16샤드, 21분, 초당 2,310개

      | | |
      |---|---:|
      | 입력 | 2,897,819 |
      | Ro5 통과 | 2,502,039 |
      | Ro5 탈락 | 395,765 |
      | SMILES 오류 | 15 |
      | 고유 Murcko 골격 | 781,760 |
      | 대표 화합물 | 1,050,446 |

- [x] 수지 검산 — 16샤드 각각 및 합계에서 `입력 = 통과 + 탈락 + 오류` 일치
- [x] 재시작 안전성 실측 — 중단 후 재실행 0.98초, 산출 파일 SHA-256 동일
- [x] 대용량 중간파일 Git 제외 처리

## 4단계 · 예측 모델 (PDF 장 13–14) — ✅ 완료

- [x] **용해도 회귀** — ESOL MLP, scaffold 분리, test MAE 0.700 / R² 0.846
- [x] **타겟 활성 모델 (pIC50)** — PyTorch 2.14.1 CPU, 결정적 모드
      - [x] JAK1 10,256개 / JAK2 12,478개 확보
      - [x] 골격 단위 분할 — JAK1·JAK2 공통 화합물이 같은 fold로 가도록 공유, 겹침 0 확인
      - [x] 두 구조 학습 — 지문 MLP와 메시지 전달 GNN

      | 모델 | RMSE | MAE | R² | 시간 |
      |---|---:|---:|---:|---:|
      | JAK1 지문 MLP | 0.6608 | 0.4887 | 0.7341 | 61.5초 |
      | JAK1 GNN | 0.6583 | 0.4924 | 0.7361 | 547.7초 |
      | JAK2 지문 MLP | 0.7396 | 0.5555 | 0.5371 | 46.8초 |

      - [x] 재현성 실측 — 같은 설정 두 번 학습해 예측 파일이 바이트 단위로 동일
      - [x] 선택성 점수 — 105만 개 채점 346초, 후보 2,000개 확정
      - [ ] JAK2 GNN 결정적 재실행 (선택, 2×2 비교표 완성용)
- [x] **ADMET 예측** — ADMET-AI 1.4.0, 별도 환경 `.venv-admet`
      - [x] pip 설치 (Docker 불필요). torch 2.5 강등을 미리 잡아 학습 환경과 분리
      - [x] 후보 2,000개 실행 — 98개 열(지표 49 + 승인약물 백분위 49), 76.5초
      - [x] **기준값 보정** — 절대 0.5가 승인 약물 93%를 탈락시키는 걸 확인하고
            "승인 약물의 90%보다 나쁘면 경고"로 교체
            ([admet_calibration.md](admet_calibration.md))
      - [x] 경고 0개 277개 / 2개 이하 1,558개

## 4.5단계 · 순위표 신뢰도 점검 — ✅ 완료

도킹 전에 리간드 기반 순위를 얼마나 믿을 수 있는지 실측했습니다.

- [x] **적용 범위** — 학습 화합물과의 최근접 Tanimoto. 후보 중앙 0.268,
      **81%가 0.40 미만(외삽)**. 승인 약물은 1.000
- [x] **학습 화합물 혼입** — 236개(11.8%)가 학습에 쓴 것, 상위 10위 중 3개.
      `in_training` 열로 분리
- [x] **절차 검증** — 양쪽 실측값이 있는 175개 중 174개(99.4%)가 실제로
      JAK1 선택적. 단 모델이 라벨을 봤으므로 일반화 검증은 아님
- [x] **선택성 점수의 한계** — 개별 활성은 r=0.855/0.865인데 차감한 선택성은
      r=0.505. 차감이 두 오차를 합침
- [x] **구조 타당성** — 상위 100위의 14%가 키나아제 억제제로 보기 어려움
      (전체 4.8%, 승인 약물 6.7%). 외삽 오류가 상위권에 몰림

## 5단계 · 도킹·병렬 (PDF 장 15–20) — ⚠️ 준비 완료, Colab 실행 대기

**Docker 없이 가는 경로를 잡았습니다.** GNINA v1.3.3이 릴리스 바이너리
(`gnina.cuda12.8.static`)를 제공해서, Colab GPU에서 바로 실행됩니다.

- [x] 수용체 준비 — 6N7A 체인 B, 2,355원자
      (KEV·물·글리세롤 제거, 인산화 타이로신 PTR1034/1035 유지, 대체 구조 1개만)
- [x] 결정 구조 KEV 분리 저장 — 28원자 31결합, RDKit 검증 통과 (C19H17ClN6O2, 396.84 Da)
- [x] 도킹 상자 좌표 확정 — 중심 (12.985, 25.442, 21.448), 크기 16.25×18.55×13.21
- [x] 재도킹 검증용 KEV 3D 재생성 (SMILES → ETKDGv3, seed 13)
- [x] 도킹 실행 스크립트 `06_dock_gnina.py` — 검증 모드 + 후보 모드
- [x] **같은 스크립트가 Docker와 바이너리 양쪽 지원** (`--gnina-binary`, `--gpu`)
      — 로컬과 Colab이 동일한 도킹 파라미터를 쓰므로 결과 비교 가능
- [x] **대조군이 들어간 도킹 대상 479개** (`12_build_docking_set.py`)

      | 역할 | 개수 | 왜 |
      |---|---:|---|
      | `positive_approved` | 9 | 시판 JAK 억제제. 안 나오면 설정이 틀린 것 |
      | `positive_known` | 40 | 실측 선택성 확인된 것 |
      | `negative_implausible` | 30 | 상위권의 펩타이드·거대고리. **도킹이 걸러내야 함** |
      | `candidate` | 400 | 실제 제안 |

- [x] **Colab 노트북** `notebooks/gnina_docking_colab.ipynb`
      — 저장소 clone만으로 입력이 다 갖춰짐, 검증 실패 시 실제로 멈추는 차단 장치 포함
- [ ] **재도킹 검증 실행** — 1순위 포즈 RMSD ≤ 2.0 Å (실패 시 6N77로 교체)
- [ ] 479개 도킹 — CNNaffinity·CNNscore·minimizedAffinity 분리 기록
- [ ] **역할별 비교** — 이상한 구조가 승인 약물만큼 점수를 받으면 도킹이
      아무것도 걸러내지 못한 것이고, 그 결과도 그대로 보고
- [ ] 병렬화 실습 — worker별 파일 분리 → ID로 합치기 → 입력 ID = 성공 + 실패 검증

## 6단계 · 스킬·보고서 (PDF 장 21–29) — ⚠️ 뼈대만 있음

- [x] `skill/SKILL.md`, `skill/screening-report/SKILL.md` 초안 존재
- [x] `.opencode/skills/` 등록본 존재
- [ ] **SKILL.md의 깨진 참조 4개 수정** (2026-12-16 확인) — 이대로면 Solar Pro4가
      없는 파일을 찾다가 재현에 실패한다. 5단계 산출물 확정 후 한 번에 고칠 것:
      | 참조 경로 | 실제 |
      |---|---|
      | `experiment/run_metadata.json` | `experiment/run_environment.json` |
      | `experiment/screening_results.csv` | 없음 — `screening/`·`screening_full/` 로 대체 |
      | `experiment/candidate_ranking.csv` | 없음 — `screening_full/selectivity_shortlist.csv` 예정 |
      | `target_selection_audit/results/chembl_activity_count_audit.csv` | `experiment/chembl_activity_count_audit.csv` |
- [ ] 실제 결과에 맞게 SKILL.md 갱신 (검산 규칙·중단 조건)
- [x] **matplotlib 그림 8개 완성** (`08_make_figures.py`, 전부 저장소 결과 파일을 읽어 그림)
      `activity_parity` · `model_cost` · `screening_funnel` · `property_distributions`
      · `model_applicability` · `selectivity_distribution` · `admet_flags`
      · `applicability_domain`
- [ ] 도킹 결과 그림 — 역할별 점수 비교 (Colab 결과 대기)
- [ ] 최종 후보 구조 그림
- [ ] OpenCode 설치
- [ ] Upstage Solar Pro 4 API 키 발급 (**사용자가 직접**)
- [ ] Solar Pro 4로 보고서 생성 → `report/final_report.docx`
- [ ] 11pt · 20페이지 이하 검증
- [ ] 새 폴더에 clone 후 재생성 테스트

## 선택 · 화학 공간 확장

- [ ] REINVENT4 사용 여부 결정 (소스는 OneDrive에 있음, CPU 비용 미검증)

---

## 사용자가 직접 해야 하는 것

| 항목 | 이유 |
|---|---|
| Upstage Solar Pro 4 API 키 | 계정 발급은 대리 불가 |

~~Docker Desktop 설치~~ — GNINA 릴리스 바이너리를 Colab GPU에서 돌리는 쪽으로
바꿔서 필요 없어졌습니다.

## 다음 한 걸음

**Colab에서 `notebooks/gnina_docking_colab.ipynb` 실행.**

런타임을 T4 GPU로 바꾸고 위에서부터 실행하면 됩니다. 저장소를 clone하므로
업로드할 파일은 없습니다. 재도킹 검증을 통과하지 못하면 노트북이 거기서
멈춥니다 — 그 상태의 도킹 결과는 읽을 수 없기 때문입니다.

끝나면 결과 zip을 `experiment/docking/` 에 풀고 커밋하면 그림 스크립트가
그 숫자를 읽습니다.

그 다음이 6단계(스킬·보고서)이고, 거기서 사용자가 직접 해야 할 것은
Solar Pro 4 API 키뿐입니다.
