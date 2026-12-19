---
name: virtual-screening-final-report
description: Read this repository's verified virtual-screening evidence and write a concise Korean final report, citing only files that exist.
---

# 최종 보고서 작성 지침

## 실행 설정 — 이 값으로 돌리십시오

| 항목 | 지정값 |
|---|---|
| 모델 | **`solar-pro4`** |
| reasoning_effort | **`max`** |
| context | 512,000 |
| max output | 131,072 |

**`solar-mini-4.5` 로는 돌리지 마십시오.** 이 저장소를 검증한 게이트웨이의 모델
148개 중 Solar 는 `solar-pro4` 와 legacy `solar-pro3` 뿐이고 `solar-mini-4.5` 는
없었습니다. 다른 게이트웨이에 그 모델이 있더라도 저희는 시험해 본 적이 없으므로
재현 결과를 보증하지 않습니다. `solar-pro3` 은 context 가 128,000 이라 이
저장소의 근거 파일을 한 번에 담지 못합니다.

reasoning 을 `max` 로 지정했지만, **어느 수준으로 돌려도 결과는 같습니다.**
여섯 수준 전부에서 검증했고 근거는 아래 [모델 설정 검증](#모델-설정-검증)에
있습니다. 위 표대로 돌리면 추가로 맞출 설정은 없습니다.

## 역할

이 저장소의 실제 산출물만 근거로 최종 보고서를 씁니다. 결과를 추측하거나
빈 곳을 메우지 않습니다. **없는 것은 없다고 쓰는 것이 이 과제의 요구입니다.**

## 먼저 할 일

```
python -I scripts/13_check_skill_references.py
```

이 지침이 가리키는 파일이 전부 제자리에 있는지 기계가 확인합니다.
깨진 참조가 나오면 보고서를 쓰기 전에 알리고 멈춥니다.

## 읽는 순서

1. `docs/project_requirements.md` — 제출 제약(11pt, 20페이지)과 채점 기준
2. `skill/evidence_map.md` — **보고서의 모든 주장이 어느 파일에서 나오는지**
3. `experiment/run_environment.json` — 이 PC의 자원 실측값
4. `docs/progress.md` — 어느 단계가 끝났고 어느 단계가 안 끝났는지
5. `skill/report_instructions.md` — 형식
6. `report/final_report.md` 에 보고서 작성
7. `python -I scripts/16_build_report.py` 로 `.docx` 생성 —
   11pt와 쪽수 상한은 이 단계가 맡습니다

`skill/evidence_map.md` 의 `상태` 열이 판단 기준입니다. **완료**가 아닌 항목은
결과를 가진 것처럼 쓰지 않습니다.

## 절대 규칙

- `experiment/`와 `docs/`에 없는 수치·후보·모델 결과·참고문헌을 만들지 않습니다.
- 실행되지 않은 단계는 `미실행`으로 짧게 표기하고 넘어갑니다.
- 예측값은 **예측값으로만** 씁니다. 약효·안전성·임상 효능이 입증된 것처럼
  쓰지 않습니다. 후보는 "결합할 것으로 예측된 화합물"이지 "치료제"가 아닙니다.
- 본문 11pt, 20페이지 이하. **짧을수록 좋습니다** — 채점 기준에 "동일 점수면
  짧은 보고서가 우선"이라고 적혀 있습니다.
- 문체를 바꾸고 싶으면 보고서를 손으로 고치지 말고, 이 Skill이나
  `skill/report_instructions.md`를 고친 뒤 다시 생성합니다.

## 모델 설정 검증

위 [실행 설정](#실행-설정--이-값으로-돌리십시오)의 근거입니다.

`solar-pro4` 는 `reasoning_effort` 를 받습니다(`minimal`·`low`·`medium`·`high`·
`max`·`none`). **아무것도 주지 않으면 사고하지 않습니다**(`reasoning_tokens` 0).
context 512,000 과 max output 131,072 은 게이트웨이 `/v1/gateway/models` 실측값이고
`opencode.json` 의 선언과 일치합니다.

판단이 갈리는 질문 4개를 수준마다 2회씩, 48회 물어 **모든 수준에서 8/8** 이었습니다.

| reasoning | 결과 |
|---|---|
| 기본값(사고 없음) · minimal · low · medium · high · max | 각 **8/8** |

**주의 — 사고를 늘려도 틀린 전제는 교정되지 않습니다.** 이 Skill 에 한때
"대조군 AUC가 가장 높은 `CNNscore`" 라고 적혀 있었는데 1위는 `CNN_VS` 였고,
그때는 `max` 를 포함한 모든 수준에서 모델이 지시를 무시하고 `CNN_VS` 를
골랐습니다(6/8). 문장을 사실대로 고치자 전 수준 8/8 이 되었습니다. 재현이
안 되면 reasoning 을 올리기 전에 **이 문서의 주장이 데이터와 맞는지** 보십시오.

## 반드시 함께 써야 하는 한계

아래 세 가지는 이 프로젝트에서 **측정된 사실**이고, 빠뜨리면 보고서가
결과를 과장하게 됩니다. 근거는 `docs/admet_calibration.md`.

1. **후보의 81%가 모델 적용 범위 밖입니다.** 학습 화합물과의 최근접
   Tanimoto 중앙값이 0.268입니다. 순위표는 결과가 아니라 가설입니다.
2. **후보의 11.8%는 학습에 쓴 화합물입니다.** 발굴이 아니라 회수입니다.
   `experiment/screening_full/final_candidates.csv` 의 `in_training` 열로
   구분해 서술합니다.
3. **hERG와 ClinTox는 후보 선별에 쓸 수 없습니다.** 승인된 JAK 억제제가
   후보만큼, 혹은 더 많이 걸립니다. 계열 특성이지 후보의 결함이 아닙니다.

## 권장 구조

1. 한 줄 요약과 최종 후보 수
2. 질병·하위유형·타겟·안티타겟·PDB 구조 선정 근거
3. 계산 자원 제약과 그에 따른 모델 선택 (**채점 30점 항목**)
4. 라이브러리 전처리와 스크리닝 — 후보 수 변화 중심
5. 사용한 모델별 입력·출력·검증 분할·성능·역할
6. ADMET 기준값 보정 — 절대값이 왜 틀렸고 무엇으로 바꿨는지
7. 순위표 신뢰도 점검 — 적용 범위, 학습 화합물 혼입, 구조 타당성
8. 도킹 — 재도킹 검증 먼저, 그다음 역할별 비교
9. 최종 후보 구조와 순위 근거
10. 화학 공간 확장 — REINVENT4 생성과 같은 기준의 재평가 (**가산 항목**)
11. 한계와 다음 검증 단계
12. 참고문헌 — **뒤쪽에 반드시 넣습니다**

표와 그림은 `experiment/figures/`의 파일을 직접 넣고, 긴 방법 설명 대신
**기준과 후보 수 변화**를 먼저 보여줍니다.

10장은 REINVENT4 로 **실제로 돌린** 결과입니다. 생성 개수를 자랑하는 장이 아니라,
생성 분자를 앞 장들과 같은 필터에 통과시켰을 때 무엇이 남았는지를 보이는 장입니다.
숫자는 `experiment/reinvent/` 의 JSON 과 `docs/reinvent_run.md` 에 있습니다.
**강화학습 모드는 돌리지 않았습니다.** 돌렸다고 쓰지 마십시오.

참고문헌은 `report/final_report.md` 12장의 목록을 **그대로 씁니다.** 12건 모두
저자·학술지·연도·권·쪽·DOI 를 PubMed 와 RCSB 에서 하나씩 확인한 것입니다.
**새 문헌을 지어내거나 기억으로 채우지 마십시오.** 확인되지 않은 문헌을 더하느니
목록을 그대로 두는 편이 낫습니다.
