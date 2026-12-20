# 기말프로젝트 준비 상태 (2026-11-23 시점 기록 — 현재 상태 아님)

> **이 문서는 과거 기록입니다.** 아래 내용은 2026-11-23 에 참인 것이고
> 그 뒤 전부 실행됐습니다. 지금 상태는 [progress.md](progress.md) 와
> [project_plan.md](project_plan.md) 를 보십시오.
>
> | 그때 | 지금 |
> |---|---|
> | 타겟 미확정 (BACE1 후보) | **JAK1** 확정, 안티타겟 JAK2 ([target_selection.md](target_selection.md)) |
> | 290만 전체 스크리닝 안 함 | 2,897,819행 완료 |
> | GPU 도킹 안 함 | Colab 에서 479개 완료 |
> | REINVENT 생성 안 함 | de novo · Mol2Mol 두 방식 완료 ([reinvent_run.md](reinvent_run.md)) |

2026-11-23에 `기말프로젝트_파이프라인.pdf`와 수업 예제 ZIP을 검토해 실행 뼈대를
정리했다. 그 시점에는 최종 질병·타겟을 확정하지 않았으며, 앞선 조사에서 BACE1은
**후보**일 뿐이었다. 따라서 이 문서는 질병 독립적 전처리와 재현성 장치만 다룬다.

## 준비된 실행 순서

1. 별도 conda 환경에 `requirements.screening.txt`를 설치한다. 기존 ADMET/GNINA
   환경과 섞지 않는다.
2. ChEMBL ID/SMILES ZIP 경로를 확인한 뒤 아래를 실행한다.

   ```powershell
   python scripts/01_screen_library.py ..\chembl_37_id_smiles.zip
   ```

   기본값은 PDF의 512개 결정론 표본, Ro5 위반 최대 1개이며 scaffold당 2개 대표를
   남긴다. 결과는 `experiment/screening/`에만 기록된다.
3. 예제 ZIP에서 Delaney CSV를 필요한 위치에 별도로 추출한 뒤 solubility 기준선을 실행한다.

   ```powershell
   python scripts/02_train_predict_solubility.py path\to\delaney-processed.csv experiment\screening\representatives.csv
   ```

4. 질병·타겟과 PDB co-crystal을 확정한 다음에만 target QSAR, ADMET, GNINA redocking과
   candidate docking을 추가한다. GNINA는 앞서 확보한 CPU 5코어 단일 리간드 2.67초
   측정값을 초기 계획값으로만 사용한다.
5. 모든 실제 산출물이 갖춰진 뒤 `skill/screening-report/SKILL.md`로 Solar Pro4 보고서를
   생성한다. 누락 단계는 `미실행`으로 남기며 수치를 채워 넣지 않는다.

## 이 문서를 쓴 시점(2026-11-23)에 실행하지 않은 것 — 지금은 전부 실행됨

- 290만 ChEMBL 전체 다운로드·스크리닝
- 질병/타겟 확정
- GPU 도킹, REINVENT 생성, target QSAR, ADMET 재실행

위 단계는 계산 비용과 과학적 선택이 필요한 본 실험이므로, 이번 "준비" 변경에는 포함하지
않았다.
