# 작업 환경 설정 기록 (2026-12-15)

이 문서는 저장소를 내려받은 **현재 PC**에서 실제로 구성하고 검증한 실행 환경을 기록한다.
수치는 모두 이 PC에서 측정한 값이며, 예측 결과나 후보 선별 결과가 아니다.

## 1. 이 PC의 계산 자원 (실측)

| 항목 | 값 |
|---|---|
| OS | Windows 11 Home 10.0.26100 |
| CPU | Intel Core i5-1135G7 @ 2.40GHz |
| 논리 코어 | 8 |
| RAM | 7.7 GB |
| GPU | Intel Iris Xe (내장) — **CUDA 사용 불가**, `nvidia-smi` 없음 |
| 여유 디스크 | 약 51 GB |
| Python | 3.10.11 |
| git / gh | 2.54.0 / 2.102.0 (`tjdbf061106-sketch` 로그인됨) |
| Docker | **미설치** (PATH에 없음) |

> **중요:** `docs/benchmark_admet_5core.md`와 `docs/benchmark_gnina_5core.md`의 실측값은
> 다른 PC에서 측정한 것이다(`reference/teacher_example/README.md`의 원본 경로가
> `C:\Users\DS\...`). 이 PC에서는 ADMET-AI와 GNINA를 아직 실행한 적이 없으므로,
> 두 벤치마크 수치를 이 PC의 처리량으로 그대로 사용하지 않는다. 이 PC에서 실행할
> 계획이면 같은 스크립트로 처리량을 **다시 측정**한다.

## 2. 구성한 Python 환경

```powershell
cd C:\Users\UserK\DL
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.screening.lock.txt
```

- 설치 버전은 [`requirements.screening.lock.txt`](../requirements.screening.lock.txt)에 고정했다.
- `.venv/`는 Git에 올리지 않는다.
- ADMET-AI와 GNINA는 의존성이 충돌하므로 **이 환경에 섞지 않는다**(아래 4절).

## 3. Git 설정

| 항목 | 값 |
|---|---|
| remote `origin` | https://github.com/tjdbf061106-sketch/2026_DSWU_DL.git |
| 브랜치 | `main` |
| `user.name` | `tjdbf061106-sketch` |
| `user.email` | GitHub noreply 주소 (공개 저장소에 개인 메일이 노출되지 않도록 설정) |

## 4. 로컬 입력 데이터 (`data/`, Git 추적 제외)

수업 자료는 `C:\Users\UserK\OneDrive - 덕성여자대학교\DL\`에 있으며, 실행에 필요한 파일만 복사했다.

| 경로 | 내용 | SHA-256 (앞 16자리) |
|---|---|---|
| `data/chembl/chembl_37_id_smiles.zip` | ChEMBL 37 ID/SMILES, **2,897,819행** | `fc7552122ff73bde` |
| `data/teacher_example_zip/delaney-processed.csv` | solubility 기준선 학습 데이터 | `8c06a76f0c6487d2` |
| `data/receptor/protein.pdb` | GNINA 벤치마크용 수용체 예제 | `55746b38d8d54c42` |
| `data/receptor/ligand.sdf` | GNINA 벤치마크용 리간드 예제 | `d0b7c10181df629c` |

`data/teacher_example_zip/`의 `experiment/`와 `report/`는 **교수님 예제 결과**이며
이 프로젝트의 결과가 아니다. 보고서 근거로 사용하지 않는다.

전체 해시와 환경 정보는 언제든 다시 기록할 수 있다.

```powershell
.\.venv\Scripts\python scripts\check_environment.py
.\.venv\Scripts\python scripts\check_environment.py --output experiment\run_environment.json
```

## 5. 이 PC에서 검증한 것 (2026-12-15 실행)

| 스크립트 | 입력 | 결과 | 소요 시간 |
|---|---|---|---|
| `scripts/01_screen_library.py` | ChEMBL ZIP 전체 스트리밍, `--sample-size 32` | 2,897,819행 통과, 표본 32개 중 Ro5 통과 28개 | 42초 |
| `scripts/02_train_predict_solubility.py` | Delaney CSV + 위 대표 28개 | scaffold split 학습, test MAE 0.700 / R² 0.846 | 9초 |

- 두 실행은 **파이프라인 동작 확인용 smoke test**이며 출력은 저장소 밖(임시 폴더)에 두고 삭제했다.
  `experiment/`에는 이 결과를 남기지 않았다.
- 기본 설정인 512개 표본으로 실행할 때도 ZIP 스트리밍 시간(약 42초)은 거의 동일하다.
  표본 수가 늘어나면 RDKit 파싱 시간만 추가된다.

## 6. 아직 준비되지 않은 것

| 항목 | 상태 | 필요한 조치 |
|---|---|---|
| ADMET-AI | 미설치 | 별도 conda/venv 환경 필요. torch 포함 약 2–3 GB 다운로드. 이 PC(RAM 7.7 GB, CPU 전용)에서 처리량 재측정 필요 |
| GNINA | 실행 불가 | Docker Desktop 미설치. 설치 파일은 OneDrive에 있으나 WSL2 + 관리자 권한 + 재부팅이 필요하므로 사용자가 직접 설치해야 한다 |
| REINVENT4 | 미설치 | 소스 ZIP은 OneDrive에 있음. CPU 전용 환경에서 학습·생성 비용을 먼저 검토할 것 |
| 질병·타겟·PDB | **미확정** | 연구 결정 사항. 확정 전에는 `configs/project.template.yaml`의 값을 `null`로 유지 |

## 7. 다음 단계

1. 질병과 타겟 단백질을 확정한다. `target_selection_audit/`의 조사 결과를 근거로 사용한다.
2. 확정 후 `configs/project.template.yaml`을 `configs/project.local.yaml`로 복사해 채운다.
3. 512개 표본으로 `01` → `02`를 실제 실행하고 결과를 `experiment/screening/`에 보존한다.
4. 타겟 활성 예측 모델을 추가하고, ADMET·도킹 환경 구축 여부를 계산 자원 기준으로 결정한다.
5. 모든 실제 산출물이 모인 뒤 `skill/screening-report/SKILL.md`로 Solar Pro4 보고서를 생성한다.
