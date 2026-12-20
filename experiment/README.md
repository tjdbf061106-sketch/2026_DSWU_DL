# 실제 실행 증거

이 폴더에는 **실제로 계산한 결과만** 넣습니다. 돌리지 않은 단계의 파일은 만들지
않고, 그 사실을 [`skill/evidence_map.md`](../skill/evidence_map.md)에 `미실행`으로
적습니다. 보고서의 각 장 끝 "근거:" 줄이 여기의 파일을 가리킵니다.

## 폴더

| 폴더 | 파일 수 | 내용 |
|---|---:|---|
| `docking/` | 61 | GNINA 479개의 점수·포즈, 재도킹 검증, 역할별 비교, 점수 선택 근거 |
| `reinvent/` | 16 | REINVENT4 생성 분자와 재평가. `mol2mol/` 이 씨앗 기반 실행 |
| `screening_full/` | 13 | 290만 전수 스크리닝, 선택성, ADMET, 적용 범위, 최종 후보 2,000개 |
| `figures/` | 13 | 보고서용 Matplotlib 그림 12개 (11개 삽입) |
| `target_audit/` | 8 | Open Targets·ChEMBL·RCSB 조회로 JAK1/JAK2/TYK2 비교 |
| `screening/` | 8 | 512개 표본 파이프라인 검산과 용해도 기준선 |
| `activity_model/` | 8 | JAK1·JAK2 활성 모델의 **가중치(`.pt`)**·성능·테스트 예측 |
| `activity_data/` | 6 | 활성 모델 학습에 쓴 ChEMBL 측정값 |
| `receptor/` | 3 | 6N7A 체인 B 수용체와 결정 리간드 KEV |

## 루트 파일

| 파일 | 내용 |
|---|---|
| `run_environment.json` | 이 PC의 실측 자원과 설치된 패키지 |
| `inputs_manifest.csv` | 내려받은 입력 파일의 출처·버전·SHA-256 |
| `filtering_summary.csv` | 단계별 기준과 전후 후보 수 |
| `chembl_activity_count_audit.csv` · `rcsb_top5_structure_audit.csv` | 타겟 선정 때 쓴 조회 결과 |
| `benchmark_admet_5core_*` · `benchmark_gnina_5core_*` | **다른 PC**에서 잰 속도 벤치마크 |

## 규칙

- 실행 설정(시드·임계값·모델 버전)은 각 폴더의 `*_summary.json` 에 결과와 **함께**
  기록합니다. 설정만 따로 모아 두면 실제로 쓴 값과 어긋날 수 있습니다.
- 비어 있는 값은 "측정하지 않음"과 "0"을 구분해 적습니다.
- 수업 예제 ZIP의 산출물은 이 폴더에 들어가지 않습니다
  ([`reference/teacher_example/`](../reference/teacher_example/README.md)).
