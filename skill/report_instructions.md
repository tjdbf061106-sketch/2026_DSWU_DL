# 보고서 형식 지침

## 쓰는 곳과 만드는 법

마크다운으로 `report/final_report.md` 에 쓰고, 그다음 변환합니다.

```
python -I scripts/16_build_report.py
```

`report/final_report.docx` 가 나옵니다. **본문 11pt와 한글 글꼴은 이 스크립트가
정하므로 직접 맞추려 하지 마십시오.** 분량 추정 쪽수도 함께 찍히니, 20쪽을
넘으면 줄이고 다시 변환합니다.

없는 그림을 참조하면 변환기가 경고하고 건너뜁니다. 그 경고가 나오면 그림
경로가 틀린 것이니 고칩니다.

- 언어: 한국어
- 우선순위: 후보가 좁혀진 근거 → 표·그림 → 짧은 해석 → 한계

## 분량

채점 기준에 "동일 점수일 때 짧은 보고서가 우선"이라고 적혀 있습니다.
20페이지는 상한이지 목표가 아닙니다. 같은 내용을 두 번 쓰지 않고,
방법 설명보다 **숫자와 그림**을 앞세웁니다.

## 그림

마크다운 이미지 문법으로 넣습니다. 경로는 `report/` 기준의 상대 경로입니다.

```
![단계별 후보 수 변화](../experiment/figures/screening_funnel.png)
```

괄호 안의 설명이 그림 아래 캡션이 됩니다. `experiment/figures/`에 있는 것만
씁니다. 현재 있는 것:

| 파일 | 보여주는 것 |
|---|---|
| `experiment/figures/screening_funnel.png` | 단계별 후보 수 변화 |
| `experiment/figures/property_distributions.png` | 물성 분포 |
| `experiment/figures/activity_parity.png` | 활성 모델 예측 대 실측 |
| `experiment/figures/model_cost.png` | 모델 비용 대비 성능 |
| `experiment/figures/model_applicability.png` | 라이브러리 예측 분포 |
| `experiment/figures/selectivity_distribution.png` | 선택성 분포 |
| `experiment/figures/admet_flags.png` | 후보 대 승인 약물 ADMET 경고율 |
| `experiment/figures/applicability_domain.png` | 학습 범위와의 거리 |

**없는 그림의 제목만 만들지 않습니다.** 해당 시각화가 없으면 없다고 씁니다.

## 숫자를 쓸 때

- 이 PC에서 잰 값과 다른 PC에서 잰 값을 섞지 않습니다.
  후자는 `experiment/benchmark_admet_5core_metadata.json` 과
  `experiment/benchmark_gnina_5core_metadata.json` 두 건뿐이고,
  보고서에서 그 사실을 밝힙니다.
- 예측값과 실측값을 같은 표에 넣을 때는 열 이름으로 구분합니다.
