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

## 5단계 · 도킹·병렬 (PDF 장 15–20) — ❌ 미착수

- [ ] Docker Desktop 설치 (**관리자 권한 + 재부팅 필요, 사용자가 직접**)
- [ ] `docker pull gnina/gnina` (PDF 기준 약 22GB, 디스크 여유 확인 필요)
- [ ] 수용체 준비 — 6N7A에서 KEV 분리 저장 후 수용체에서 제거
- [ ] **재도킹 검증** — KEV가 원래 자세를 재현하는지 먼저 확인 (실패 시 6N77)
- [ ] 상위 후보 도킹 — affinity와 CNN pose score 분리 기록, 실패 ID도 기록
- [ ] 병렬화 실습 — worker별 파일 분리 → ID로 합치기 → 입력 ID = 성공 + 실패 검증

## 6단계 · 스킬·보고서 (PDF 장 21–29) — ⚠️ 뼈대만 있음

- [x] `skill/SKILL.md`, `skill/screening-report/SKILL.md` 초안 존재
- [x] `.opencode/skills/` 등록본 존재
- [ ] 실제 결과에 맞게 SKILL.md 갱신 (검산 규칙·중단 조건)
- [ ] matplotlib 그림 생성 — 단계별 후보 수, 점수 분포, 최종 구조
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

**PyTorch 설치 → JAK1 활성 예측 모델.** 3단계 전체 확대보다 먼저 해야 한다.
활성 모델이 있어야 수십만 개 후보를 의미 있게 줄일 수 있고, 그 전에 후보를 290만 개로
늘리면 다음 단계에서 감당할 수 없다.
