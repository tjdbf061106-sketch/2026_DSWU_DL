# REINVENT4 실행 기록

2026-12-20 실행. 이 문서는 무엇을 돌렸고 무엇이 막혔는지를 측정값으로 남긴다.

## 처음에 막혔던 이유 (기록 정정)

2026-12-19까지 `docs/environment_setup.md` 와 `docs/project_plan.md` 는 REINVENT4 를
"소스는 있으나 CPU 비용 미검증" 때문에 돌리지 않았다고 적고 있었다. **그 서술은
검증하지 않은 추측이었고, 틀렸다.** 실제 장벽은 둘이었다.

| 장벽 | 확인한 내용 | 해결 |
|---|---|---|
| 소스가 비어 있었음 | OneDrive 의 `REINVENT4-main` 등 3개 사본은 폴더만 있고 `reinvent/` 아래 `.py` 가 5개뿐이었다(정상은 577개). 압축 해제가 중간에 끊긴 상태 | `reinvent4-source-full.zip` 을 빈 디렉터리에 다시 풀었다 |
| Python 버전 | REINVENT4 는 `>=3.11` 을 요구하고 이 PC 기본 파이썬은 3.10.11 | miniconda 로 3.11 환경을 따로 만들었다 |

CPU 비용은 장벽이 아니었다. **생성은 CPU로 75초 걸렸다.** 비싼 것은 강화학습이지
prior 에서 샘플링하는 것이 아니다.

## 환경

| 항목 | 값 |
|---|---|
| REINVENT | 4.8.24 (`reinvent4-source-full.zip`) |
| Python | 3.11 (conda 환경 `reinvent`, conda-forge) |
| torch | 2.12.0+cpu — `torch.cuda.is_available()` False |
| 추가 설치 | scipy 1.17.1 (`runmodes/utils/plot.py` 가 요구) |
| 장치 | CPU. 이 PC 에 CUDA 장치가 없다 |

설치는 `pip install <소스>` 가 하위 패키지를 누락시켜 실패했다. 소스 트리를
`PYTHONPATH` 로 지정해 `python -m reinvent` 로 실행했다.

## prior

| 항목 | 값 |
|---|---|
| 파일 | `reinvent_pubchem.prior` (de novo, 목표 비특이) |
| 크기 | 23,528,840 바이트 |
| MD5 | `75052d5e93b2470e9c6684d369704f5f` |
| 출처 | Zenodo 10.5281/zenodo.15641296 |

같은 파일을 두 경로로 받아 대조했다. 수업에서 받은 `REINVENT4_PubChem_Prior_Bundle.zip`
안의 것과 Zenodo 에서 직접 받은 것이 **바이트 단위로 동일**했고, 번들 README 가
명시한 MD5 와도 일치했다.

## 실행

```toml
run_type = "sampling"
device = "cpu"

[parameters]
model_file = "reinvent_pubchem.prior"
output_file = "generated_5000.csv"
num_smiles = 5000
unique_molecules = true
randomize_smiles = true
```

`python -m reinvent --seed 13 sample5000.toml` — 75초.

## 재평가

생성 분자를 라이브러리와 **같은 스크립트**에 넣었다. 필터를 다시 구현하지 않은
이유는, 두 번째 사본은 원본과 어긋날 수 있는 사본이기 때문이다.

| 순서 | 명령 | 남은 개수 |
|---|---|---:|
| 1 | `scripts/25_evaluate_generated.py` | 5,000 → 4,477 |
| 2 | `scripts/09_score_selectivity.py` | 4,477 → 45 |
| 3 | `scripts/11_applicability_domain.py` | 45 (적용 범위 안 3) |
| 4 | `scripts/26_figure_generated.py` | 그림·비교표 |

결과 수치는 보고서 10장과 `experiment/reinvent/` 의 JSON 에 있다.

## 씨앗 기반 실행 (Mol2Mol)

지침서 2.3-5 는 "**선별된 분자를 바탕으로** 새로운 구조를 생성"하라고 적고
있다. 위의 de novo 실행은 그 조건을 만족하지 않으므로 한 번 더 돌렸다.

| 항목 | 값 |
|---|---|
| prior | `pubchem_ecfp4_with_count_with_rank_reinvent4_dict_voc.prior` |
| 크기 · MD5 | 81,205,029 바이트 · `97a16081c3b5897b9e900d2f448e0bf6` |
| 출처 | Zenodo 10.5281/zenodo.15641296 |
| 씨앗 | 보고서 9.2 의 네 화합물 (리간드 모델과 도킹을 모두 통과) |
| 설정 | `num_smiles=500` × 씨앗 4개, `sample_strategy="multinomial"`, seed 13 |
| 시간 | CPU 23분 35초 |

de novo 와 달리 Mol2Mol 은 씨앗과의 Tanimoto 를 함께 내놓는다. 중앙값 0.769,
20.4% 가 0.7 미만이다. 씨앗별 생성 수는 362~437 개로 고르다.

재평가는 de novo 와 **같은 명령**을 `--output-dir experiment/reinvent/mol2mol`
로만 바꿔 돌렸다.

결과의 요지는 두 방식의 대비다. 통과율 1.01% 대 75.6%, 적용 범위 밖 93.3%
대 27.4%. 씨앗을 주면 모델이 판단할 수 있는 영역에 머문다. 다만 그것이
"좋은 후보" 라는 뜻은 아니다 — 씨앗과 닮아 모델이 높게 보는 것이고, 도킹으로
거르지 않았다.

## 돌리지 않은 것

**강화학습 모드.** 보상 함수로 쓸 JAK1·JAK2 모델이 상위 후보의 93.3% 에서
적용 범위 밖이다. 그 상태로 최적화하면 분자를 모델의 오차 쪽으로 끌고 갈 수
있다. 적용 범위를 넓히는 것이 먼저다.

**생성 분자 도킹.** 도킹은 Colab 에서 돌렸고 479개에 16.5시간이 걸렸다
(묶음 24개, `docs/progress.md`). 생성 후보 — de novo 45개와 Mol2Mol 1,077개 —
를 더 걸 시간이 남지 않았다. 따라서 10장의 결론은 **리간드 기반 예측까지**이고,
두 경로 모두 구조 기반 확인은 하지 않았다.
