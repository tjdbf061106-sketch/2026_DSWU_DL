---
name: screening-report
description: Verify this project's screening artefacts are present and self-consistent before any report claim is drafted.
---

# 보고서 작성 전 검산 관문

이 Skill은 **결과를 만들어내지 않습니다.** 보고서에 숫자를 쓰기 전에,
그 숫자가 저장소 안에서 앞뒤가 맞는지 확인하는 단계입니다.
작성 지침은 `skill/SKILL.md`, 주장과 파일의 연결은 `skill/evidence_map.md`.

**실행 모델은 `solar-pro4`, `reasoning_effort` 는 `max` 입니다.**
`solar-mini-4.5` 는 검증한 게이트웨이에 없으므로 쓰지 마십시오.
자세한 근거는 `skill/SKILL.md` 의 "실행 설정" 과 "모델 설정 검증".

하나라도 어긋나면 **멈추고 무엇이 어긋났는지 보고합니다.** 고쳐 쓰거나
그럴듯하게 메우지 않습니다.

## 0. 참조 무결성

```
python -I scripts/13_check_skill_references.py
```

`깨짐`이 0이어야 합니다. `실행 대기`는 `skill/evidence_map.md`가 해당
단계를 미실행이라고 선언한 경우이며, 그 항목은 보고서에서도 미실행입니다.

## 1. 표본 스크리닝 검산

- `experiment/screening/counts.json` 의 `status` 가 `success`
- `experiment/screening/representatives.csv` 의 고유 `chembl_id` 수 =
  `experiment/screening/counts.json` 의 대표 화합물 수
- `experiment/screening/audit.csv` 에서 각 대표가 정확히 한 번,
  상태 `representative` 로 나타남

## 2. 전체 라이브러리 검산

`experiment/screening_full/full_library_summary.json` 에서:

- `입력 행 수 = Ro5 통과 + Ro5 탈락 + SMILES 오류` 가 **샤드별로도 전체로도** 성립
- 샤드 수와 완료 샤드 수가 일치

이 등식이 깨지면 화합물이 사라졌거나 두 번 세어진 것입니다.

## 3. 활성 모델 검산

`experiment/activity_model/JAK1_model_summary.json`,
`experiment/activity_model/JAK2_model_summary.json` 에서:

- 분할이 **골격 단위**이고, train/valid/test 사이 골격 겹침이 **0**
- 두 타겟 모델의 지문 설정(`fp_bits`, radius)이 동일 —
  다르면 선택성 차감이 성립하지 않음
- 보고하는 성능은 **test 셋** 값. valid 값을 성능으로 쓰지 않음

## 4. 선택성 점수 검산

`experiment/screening_full/selectivity_summary.json` 에서:

- 선택성 = `JAK1 예측 − JAK2 예측` 이고, 두 예측이 **같은 구조의 모델**에서 나옴
- 후보 수와 임계값(`min_primary`)이 기록돼 있음

## 5. ADMET 검산

`experiment/screening_full/admet_summary.json` 에서:

- 경고 기준이 **승인 약물 대비 백분위**. 절대 0.5 기준이면 잘못된 것 →
  `docs/admet_calibration.md` 참조
- 같은 기준을 `experiment/screening_full/admet_reference/admet_summary.json`
  의 승인 약물에도 적용한 결과가 있음
- 후보와 승인 약물의 경고율 차이가 작은 지표(hERG, ClinTox)는
  **선별 근거로 쓰지 않음**

## 6. 적용 범위 검산

`experiment/screening_full/applicability_summary.json` 에서:

- 외삽 비율과 학습 화합물 혼입 수가 기록돼 있음
- 보고서가 **발굴한 후보**와 **회수한 기존 화합물**을 구분함
  (`experiment/screening_full/final_candidates.csv` 의 `in_training`)

## 7. 도킹 검산

- `experiment/docking/redock_KEV_result.json` 의 `passed` 가 `true`.
  **거짓이면 후보 도킹 결과를 보고서에 쓰지 않습니다.**
- `experiment/docking/docking_scores_partial.csv` 에 479개가 모두 있고
  `experiment/docking/docking_set.csv` 의 입력과 대응함.
  파일 이름의 `partial` 은 부분 실행 중에 붙인 이름이고 내용은 전체입니다.
- `experiment/docking/docking_partial_summary.json` 의 `by_role` 이
  역할마다 `planned` 중 `docked` 가 몇 개인지 말합니다. 그 수를 쓰십시오.
- **네 점수 중 무엇을 읽을지는 `experiment/docking/score_comparison.json` 이 정합니다.**
  `CNNscore` 로 읽고 `CNNaffinity` 로 읽지 않습니다. **`CNNscore` 가 AUC 1위라서가
  아닙니다.** 1위는 `CNN_VS`(0.914 대 0.911)이지만 차이가 +0.003이고
  `experiment/docking/score_choice_bootstrap.json` 의 95% 구간이 0을 포함해
  대조군 70개로는 구분되지 않습니다. `CNN_VS` 는 `CNNaffinity` 를 곱한 값이라
  크기 편향이 섞이고 0~1 확률이 아니어서 대조군 중앙값을 기준선으로 쓸 수
  없습니다. 그래서 성질로 골랐습니다 — 이 이유를 보고서에 적으십시오.
  `CNNaffinity` 는 분자가 클수록 높아져 음성 대조군을 걸러내지 못합니다.
- 점수는 **역할별로** 비교. 순위표 맨 위만 읽지 않음
- **리간드 모델 순위와 도킹 순위를 합치지 않습니다.**
  `experiment/docking/docking_rank_summary.json` 의 `rank_agreement_spearman` 이 +0.019 입니다.
  두 순위는 단위가 달라 평균 낼 수 없고, 둘 다 통과한 것만 추립니다.

## 8. 서술 금지 사항

- 예측 점수를 약효·안전성·임상 효능의 근거로 쓰지 않습니다.
- 용해도 MLP는 **교육용 기준선**입니다. 결합력도 독성도 아닙니다.
- 도킹 점수는 순위를 돕는 수단이지 결합의 증명이 아닙니다.
- 교수님 예제 ZIP의 `experiment/` 나 `report/` 를 이 프로젝트의 결과로
  쓰지 않습니다.
