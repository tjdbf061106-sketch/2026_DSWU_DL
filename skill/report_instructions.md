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

**그림은 본문에 삽입합니다. 링크로 걸면 안 됩니다.** 둘은 느낌표 하나
차이지만 결과가 다릅니다 — 링크는 `.docx` 에 파란 글씨만 남고 그림은 안
들어갑니다. 채점 기준이 `matplotlib` 시각화를 30점 항목으로 못박고 있으므로,
그림이 하나도 삽입되지 않으면 변환기가 거부합니다.

```
아니오   [experiment/figures/model_cost.png](../experiment/figures/model_cost.png)
예       ![모델 비용 대비 성능](../experiment/figures/model_cost.png)
```

경로는 `report/` 기준의 상대 경로이므로 `../experiment/figures/...` 입니다.
괄호 안의 설명이 그림 아래 캡션이 되니, 파일 이름이 아니라 **그림이 무엇을
보여주는지** 적습니다.

그림은 그것을 설명하는 문단 **바로 아래**에 놓습니다. 부록에 몰아넣으면
읽는 사람이 본문과 그림을 왔다 갔다 해야 합니다.

`experiment/figures/`에 있는 것만 씁니다. 현재 있는 것:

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
| `experiment/figures/docking_roles.png` | 역할별 CNNscore 분포 (대조군 대 후보) |
| `experiment/figures/rank_vs_docking.png` | 리간드 모델 순위 대 CNNscore, 대조군 기준선 |
| `experiment/figures/top_candidates.png` | **리간드 모델** 상위권에서 뼈대가 서로 다른 8개의 구조 |

**`experiment/figures/top_candidates.png` 는 도킹이 통과시킨 후보의 그림이 아닙니다.**
`final_rank`(리간드 모델 순위)로 정렬해 뼈대가 겹치지 않는 앞쪽 8개를
그린 것이고, 모델 순위 1~12위에 해당합니다. 도킹 기준을 넘은 4개는
모델 순위 180·375·232·317위라 **이 그림에 한 개도 없습니다.** 도킹 통과
후보를 이야기하는 문단 아래에 이 그림을 놓으면 읽는 사람이 속습니다.
그 넷은 표로만 제시하고, 그림이 필요하면 `experiment/figures/rank_vs_docking.png` 를 씁니다.

**없는 그림의 제목만 만들지 않습니다.** 해당 시각화가 없으면 없다고 씁니다.

## 숫자를 쓸 때

- 이 PC에서 잰 값과 다른 PC에서 잰 값을 섞지 않습니다.
  후자는 `experiment/benchmark_admet_5core_metadata.json` 과
  `experiment/benchmark_gnina_5core_metadata.json` 두 건뿐이고,
  보고서에서 그 사실을 밝힙니다.
- 예측값과 실측값을 같은 표에 넣을 때는 열 이름으로 구분합니다.

## 문장을 줄이는 법

채점 기준의 "불필요한 문장 최소화"는 분량이 아니라 **밀도** 이야기입니다.
근거 파일 경로를 문장마다 괄호로 달면 읽는 흐름이 끊깁니다.

- 한 문단은 **세 문장 이하**로 끊습니다.
- 숫자가 셋 이상 나오면 문장 대신 **표**로 씁니다.
- 근거 파일은 본문에 흩지 말고 **표의 마지막 열**이나 **부록**에 모읍니다.
  본문에는 그 수치가 무엇을 뜻하는지만 씁니다.
- 방법을 설명하기 전에 **결과부터** 씁니다. 읽는 사람이 알고 싶은 것은
  후보가 몇 개로 줄었고 왜 줄었는지입니다.

아래는 같은 내용을 두 가지로 쓴 것입니다.

```
아니오  전처리에서 후보 수 변화의 핵심은 Ro5로 395,765개가 탈락하고 골격
        대표로 1,050,446개로 압축된 것이다([experiment/filtering_summary.csv]
        (experiment/filtering_summary.csv), [experiment/screening/counts.json]
        (experiment/screening/counts.json), [experiment/screening/audit.csv]
        (experiment/screening/audit.csv)).

예      290만 개가 105만 개로 줄었다. 둘로 나눠 보면 Ro5 위반이 39.6만 개,
        골격 중복이 145만 개다.

        | 단계 | 남은 수 | 근거 |
        |---|---:|---|
        | 입력 | 2,897,819 | `experiment/inputs_manifest.csv` |
        | Ro5 통과 | 2,502,039 | `experiment/screening_full/full_library_summary.json` |
        | 골격 대표 | 1,050,446 | `experiment/filtering_summary.csv` |
```
