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
| 여유 디스크 | 19.8 GB / 210.3 GB (2026-12-20 실측) |
| Python | 3.10.11 |
| git / gh | 2.54.0 / 2.102.0 (`tjdbf061106-sketch` 로그인됨) |
| Docker | **미설치** (PATH에 없음) |

> **중요:** `docs/benchmark_admet_5core.md`와 `docs/benchmark_gnina_5core.md`의
> 처리량 수치는 **다른 PC에서 측정한 것**이므로 이 PC의 처리량으로 쓰지 않는다.
> 보고서 3장도 그렇게 표시해 두었다.
>
> 그 뒤 실행 상황은 달라졌다. **ADMET-AI 는 이 PC에서 돌렸고**(1.4.0, 별도
> 가상환경), **GNINA 는 이 PC가 아니라 Colab GPU에서 돌렸다**(v1.3.3). 어느
> 쪽도 위 두 벤치마크 수치를 다시 잰 것은 아니다. 실행 결과는 6절에 있다.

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

## 6. 환경 구축 결과

| 항목 | 상태 | 실제로 한 것 |
|---|---|---|
| ADMET-AI | **설치·실행 완료 (1.4.0)** | Docker 없이 pip로 설치했다. 의존성 충돌을 피해 별도 가상환경 `.venv-admet`으로 분리했다. 후보 2,000개 예측 완료 |
| GNINA | **실행 완료 (v1.3.3)** | 이 PC는 CUDA가 없어 Docker Desktop을 설치해도 GPU를 못 쓴다. **Colab에서 바이너리로 실행**했다. 479개를 16.5시간, 24묶음으로 나눠 처리 |
| 질병·타겟·PDB | **확정** | 류마티스 관절염 · JAK1 · 안티타겟 JAK2 · PDB 6N7A 체인 B ([target_selection.md](target_selection.md)) |
| REINVENT4 | **설치·실행 완료 (4.8.24)** | 별도 conda 환경(Python 3.11)에 설치. CPU 로 분자 5,000개 생성에 75초. 강화학습 모드는 돌리지 않았다 — `docs/reinvent_run.md` |

Docker를 설치하지 않은 것은 회피가 아니라 **자원 판단**이다. GNINA의 CNN 채점은
GPU에서 의미 있게 빨라지는데(같은 분자 GPU 30.6초 대 CPU 104.0초, 3.40배) 이 PC에는
CUDA 장치가 없다. Docker가 있어도 CPU로만 돌아간다. 그래서 환경을 Colab으로 옮겼다.

## 7. 실행 순서 (실제로 돌린 순서)

1. 질병·타겟 확정 — `docs/target_selection_audit/`의 질환·타겟 22개 비교를 근거로 JAK1 선택
2. 512개 표본으로 `01` → `02`를 검증한 뒤 전체로 확장
3. 활성 모델 학습(`03`), 전체 라이브러리 스크리닝(`07`), 선택성(`09`), ADMET(`10`),
   적용 범위(`11`)
4. 수용체 준비(`04`) → 도킹 집합 구성(`12`) → Colab 도킹(`17`).
   `21_check_gpu.py`가 GPU 실사용을 시간으로 재고, 통과해야 도킹이 시작된다
5. 집계(`20`, `22`)와 그림(`08`)
6. `skill/`로 Solar Pro 4 보고서 생성 → `16_build_report.py`로 DOCX 변환
