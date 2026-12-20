# 프로젝트 계획 및 의사결정 기록

## 현재 단계

**스크리닝부터 도킹까지 실행을 마쳤고 보고서가 나왔다.** 단계별 진행과 측정값은
[progress.md](progress.md), 최종 결과는 [../report/final_report.md](../report/final_report.md)에 있다.

## 결정한 항목

| 항목 | 결정 | 근거 |
|---|---|---|
| 질병·타겟 | 류마티스 관절염 · **JAK1** (억제) | [target_selection.md](target_selection.md). 질환·타겟 22개 감사 후 JAK2 선택성 축 때문에 선택 |
| 안티타겟 | **JAK2** | 선택성 점수 = 예측 JAK1 − 예측 JAK2 |
| PDB 구조 | **6N7A** 체인 B (백업 6N77) | [receptor_preparation.md](receptor_preparation.md). 재도킹 RMSD 0.316 Å 통과 |
| 라이브러리 | ChEMBL 37 전체 2,897,819행 | Ro5 1위반 허용, 골격당 대표 2개 |
| 계산 환경 | 이 PC(CPU 전용) + **Colab T4/CPU** | CUDA·Docker 없음. GNINA는 Colab |
| 활성 예측 | Morgan 지문 MLP (JAK1·JAK2 각각) | GNN도 학습했으나 이득이 비용에 못 미쳐 미채택 |
| ADMET | ADMET-AI 1.4.0 | 절대 임계값 대신 **승인 약물 90백분위**로 보정 ([admet_calibration.md](admet_calibration.md)) |
| 도킹 | GNINA v1.3.3, CNNscore | 479개(대조군 79 + 후보 400) |
| 순위화 | 예측 JAK1 ≥ 7.0 + 선택성 순 → 도킹 교차 | 두 방법 모두 통과 4개 |
| 보고서 | Solar Pro 4 + `skill/` | 20쪽, 본문 11pt |

## 쓰지 않기로 한 것

- **REINVENT4 강화학습 — 미실행.** 생성(sampling)은 2026-12-20 에 CPU 로 돌렸고
  결과는 보고서 10장에 있다. 돌리지 않은 것은 강화학습 모드다. 보상으로 쓸
  JAK1·JAK2 모델이 상위 후보의 93%에서 적용 범위 밖이라, 모델의 오차 쪽으로
  최적화될 수 있다. `docs/reinvent_run.md` 참고.
- **메시지 전달 GNN — 학습은 했으나 스크리닝에 미사용.** JAK1은 9배를 써서 RMSE
  0.4%, JAK2는 15배를 써서 2.8% 줄였다. 이득이 비용에 못 미쳐 지문 MLP로 돌렸다.
- **CNNaffinity·minimizedAffinity — 미채택.** 대조군 AUC 0.711·0.625로 거의 가르지
  못했고 분자 크기에 끌렸다. 보고서 8.1장 참고.

## 이 프로젝트에서 지킨 규칙

1. 수치는 추정하지 않고 측정한다. 쪽수는 Word로, 속도는 시간을 재서 확인한다.
2. 실행하지 않은 단계는 **미실행**으로 남기고 결과를 만들어 쓰지 않는다.
3. 답을 아는 대조군을 섞어 돌린다. 대조군이 갈리지 않으면 결과를 읽지 않는다.
4. 보고서의 모든 수치는 `experiment/`의 파일로 되짚을 수 있어야 한다.
