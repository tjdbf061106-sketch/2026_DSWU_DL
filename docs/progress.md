# 진행 상황 체크리스트

파이프라인 PDF 3장의 6단계 순서를 기준으로 한다. 상태는 저장소 파일로 확인한다.
마지막 갱신: 2026-12-15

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

## 3단계 · 후보 거르기 (PDF 장 8–12) — ⚠️ 부분 완료

- [x] ChEMBL 전체 행 수 확인 — 2,897,819
- [x] 512 표본 Ro5 + scaffold 실행 — 453 통과 → 442 골격 → 449 대표
- [x] 단계별 수·제외 사유 기록 — `experiment/filtering_summary.csv`
- [ ] **전체 290만 개로 확대** ← PDF 8장이 허용, 탐색 다양성 점수에 직결
      - [ ] 스트리밍 스크립트 작성 (현재 `01_screen_library.py`는 메모리 한계로 전체 불가)
      - [ ] 실행 (단일코어 추정 50분, 970 분자/초 실측 기반)
      - [ ] 대용량 중간파일 Git 제외 처리

## 4단계 · 예측 모델 (PDF 장 13–14) — ⚠️ 1/3 완료

- [x] **용해도 회귀** — ESOL MLP, scaffold 분리, test MAE 0.700 / R² 0.846
- [ ] **타겟 활성 모델 (pIC50)** ← 다음 할 일
      - [x] JAK1 학습 데이터 10,256개 확보
      - [x] JAK2 학습 데이터 12,478개 확보
      - [ ] PyTorch (CPU) 설치
      - [ ] GNN 또는 지문 기반 모델 학습 — **골격 단위 분할 필수** (공통 화합물 8,278개 누출 방지)
      - [ ] held-out 성능 기록 후 후보 점수 부여
      - [ ] JAK1 − JAK2 선택성 점수 계산
- [ ] **ADMET 예측**
      - [ ] ADMET-AI 설치 (별도 환경, 약 2–3GB)
      - [ ] 후보에 대해 실행 (41개 엔드포인트, BBB·용해도·logP 포함)
      - [ ] 엔드포인트 방향(양성=유해 vs 흡수) 확인 후 임계값 결정

## 5단계 · 도킹·병렬 (PDF 장 15–20) — ⚠️ 준비 완료, 실행은 Docker 대기

**Docker 없이 할 수 있는 준비는 모두 끝냈습니다.** 자세한 근거는
[receptor_preparation.md](receptor_preparation.md).

- [x] 수용체 준비 — 6N7A 체인 B, 2,355원자
      (KEV·물·글리세롤 제거, 인산화 타이로신 PTR1034/1035 유지, 대체 구조 1개만)
- [x] 결정 구조 KEV 분리 저장 — 28원자 31결합, RDKit 검증 통과 (C19H17ClN6O2, 396.84 Da)
- [x] 도킹 상자 좌표 확정 — 중심 (12.985, 25.442, 21.448), 크기 16.25×18.55×13.21
- [x] 재도킹 검증용 KEV 3D 재생성 (SMILES → ETKDGv3, seed 13)
- [x] 도킹 실행 스크립트 `06_dock_gnina.py` — 검증 모드 + 후보 모드, Docker 사전 점검 포함
- [ ] Docker Desktop 설치 (**관리자 권한 + 재부팅 필요, 사용자가 직접**)
- [ ] `docker pull gnina/gnina:v1.3.3` (PDF 기준 약 22GB — 이 PC에서 미측정)
- [ ] **재도킹 검증 실행** — 상위 포즈 RMSD ≤ 2.0 Å 확인 (실패 시 6N77로 교체)
- [ ] 상위 후보 도킹 — CNNaffinity·CNNscore·minimizedAffinity 분리 기록, 실패 ID도 기록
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
- [x] matplotlib 그림 — 활성 모델 정확도(`activity_parity`), 모델 비용 대비 성능(`model_cost`)
- [ ] matplotlib 그림 — 깔때기·물성 분포 (코드 작성 완료, 전체 스크리닝 결과 대기)
- [ ] matplotlib 그림 — 선택성 분포, 최종 후보 구조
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
| Docker Desktop 설치 | 관리자 권한·WSL2·재부팅 필요 |
| Upstage Solar Pro 4 API 키 | 계정 발급은 대리 불가 |

## 다음 한 걸음

**JAK2 활성 모델 재학습 (메모리 확보 후).** JAK1은 결정적 모드로 끝났지만
JAK2 파일은 아직 이전 비결정적 실행본이다. 선택성 점수가
`JAK1 예측 − JAK2 예측` 이라, 두 모델이 같은 조건·같은 구조여야 그 차이를
화합물의 성질로 읽을 수 있다.

그 다음은 Docker 설치 → 재도킹 검증. 도킹 입력은 이미 전부 준비돼 있다.
