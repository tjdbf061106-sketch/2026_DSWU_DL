# 타겟 선정 기록 (2026-12-15)

PDF 6–7장이 요구하는 형식: **질병 · 하위유형 › 단백질 · 역할 › 조절 방향 › 근거 URL › 구조 ID**

> 류마티스 관절염 · 중등도–중증 활동성(csDMARD 불충분 반응) › **JAK1**, 사이토카인
> 수용체의 JAK-STAT 신호 전달 키나아제 › **억제(INHIBITOR)** ›
> [Open Targets](https://platform.opentargets.org/evidence/ENSG00000162434/MONDO_0008383) ·
> [UniProt P23458](https://www.uniprot.org/uniprotkb/P23458) ›
> **[PDB 6N7A](https://www.rcsb.org/structure/6N7A)**

안티타겟(선택성 축): **JAK2** — 억제 시 빈혈·혈소판감소 위험과 연결되는 조혈 신호 경로.

---

## 0. 질환·타겟 22개를 먼저 감사했다

2026-11-18에 질환·타겟 조합 **22개**를 놓고 비교했고, 그중 **21개 표적**의 활성 수를
ChEMBL API 로 실제 조회했다(NMDA/GABA-A 는 단일 표적 ID 를 확정하지 못해 제외).
구조와 결합 리간드의 실재는 상위 5개를 RCSB 에서 확인했다. 기록은
[`docs/target_selection_audit/`](target_selection_audit/README.md)에 있고 재실행도 된다.

그 감사의 권고는 **알츠하이머병 — BACE1**이었고, JAK1은 "높음, **선택성 필요**"로
분류됐다. 최종 선택은 JAK1으로 **바꿨다.**

**바꾼 이유:** 감사가 JAK1에 조건으로 붙인 "선택성"이 오히려 이 프로젝트의 축이 되기
때문이다. JAK2를 안티타겟으로 두면 선택성을 말로 주장하지 않고 **계산**할 수 있다.
두 타겟 모두 모델을 세울 만큼 데이터가 있어서(학습 화합물 JAK1 10,256개 ·
JAK2 12,478개) 각각 활성 모델을 만들고, **예측 JAK1 pChEMBL − 예측 JAK2 pChEMBL**
을 선택성 점수로 쓸 수 있다. 안티타겟이 추상적 위험이 아니라 숫자가 되는 구조다.

JAK2 억제가 왜 피해야 할 일인지는 5장에 적었다. 선택성 점수의 한계(두 예측의 오차가
함께 커진다)는 보고서 5.4장에 수치로 남겼다.

## 1. 질병

| 항목 | 값 | 출처 |
|---|---|---|
| 질병 | rheumatoid arthritis | [MONDO_0008383](https://platform.opentargets.org/disease/MONDO_0008383) |
| 치료 영역 | musculoskeletal or connective tissue disease; immune system disorder | Open Targets |
| 연관 타겟 수 | 8,420 | Open Targets, 2026-12-15 조회 |

## 2. 하위유형 — 혈청형이 아니라 치료 단계로 정의

Open Targets 온톨로지가 제공하는 RA 하위유형은 두 가지다.

| 하위유형 | ID | 연관 타겟 수 | 상위 연관 타겟 | JAK1 포함 여부 |
|---|---|---:|---|---|
| ACPA-positive RA | EFO_0009459 | 120 | TYK2 0.533, CTLA4 0.498, PTPN22 0.468 | **상위 50위 내 없음** |
| ACPA-negative RA | EFO_0009460 | 19 | PTPN22 0.432, ANKRD55 0.335 | **상위 50위 내 없음** |
| (상위 개념) RA | MONDO_0008383 | 8,420 | TYK2 0.764, IL6R 0.752, IL12B 0.745, **JAK1 0.719** | 포함 |

**JAK1은 두 혈청형 하위유형 어느 쪽에도 연관 근거가 없다.** 혈청형 하위유형의 근거는
유전적 연관(genetic_association)이 중심이고, JAK1의 근거는 상위 RA 개념에서의
임상·승인약(clinical) 중심이기 때문이다. 따라서 **ACPA 양성/음성으로 하위유형을 좁히면
JAK1과의 연결이 근거 없이 끊긴다.**

그래서 하위유형은 **승인된 JAK 억제제의 실제 적응 환자군**으로 정의한다:
**중등도–중증 활동성 류마티스 관절염 중 메토트렉세이트 등 csDMARD에 불충분 반응한 성인.**
이 정의는 아래 4절의 승인 약물 목록이 근거다.

> 한계: 이 하위유형은 온톨로지 ID가 아니라 임상 적응증 기반 정의다. 유전적 근거로
> 하위유형을 좁히려면 ACPA 양성 RA + TYK2(0.533) 조합이 더 적합하며, 그 경우 타겟을
> 바꿔야 한다.

## 3. 타겟 단백질

| 항목 | 값 |
|---|---|
| 심볼 / 이름 | JAK1 / Tyrosine-protein kinase JAK1 |
| UniProt | [P23458](https://www.uniprot.org/uniprotkb/P23458) (전장 1,154 aa) |
| Ensembl | ENSG00000162434 |
| ChEMBL | [CHEMBL2835](https://www.ebi.ac.uk/chembl/target_report_card/CHEMBL2835/) |
| RA 연관 점수 | 0.7187 (임상 근거 0.993) |
| 조절 방향 | **억제** — ChEMBL mechanism 17건 전부 `INHIBITOR` |

### 선정 이유

1. **학습 데이터량.** 중복 제거 후 고유 화합물 10,256개, Murcko 골격 3,864종, assay 583개.
   후보였던 TYK2(5,920개 / 2,290골격)보다 1.7배 많다.
2. **구조 가용성.** 약물 크기 리간드를 포함한 2.0 Å 이하 X-ray 구조 12개 이상.
3. **승인 약물 존재.** 아래 4절.

## 4. 조절 방향의 근거 — ChEMBL 승인 약물

JAK1을 표적으로 하는 phase 4(승인) 약물: **바리시티닙, 우파다시티닙, 필고티닙,
룩솔리티닙, 아브로시티닙, 모멜로티닙, 데우룩솔리티닙**. phase 3: 이타시티닙, 브레포시티닙.
전부 작용 유형이 `INHIBITOR`이며, 바리시티닙·우파다시티닙·필고티닙이 RA 적응증이다.

출처: `https://www.ebi.ac.uk/chembl/api/data/mechanism.json?target_chembl_id=CHEMBL2835`

## 5. 안티타겟 JAK2 — 선택성 축

RA에서 JAK1 선택성이 중요한 이유는 JAK2 억제가 적혈구·혈소판 생성 신호(EPO·TPO)를
함께 막기 때문이다. 우파다시티닙·필고티닙이 JAK1 선택성을 지향하는 배경이다.

| 항목 | JAK1 | JAK2 |
|---|---:|---:|
| ChEMBL ID | CHEMBL2835 | CHEMBL2971 |
| 고유 화합물 | 10,256 | 12,478 |
| 고유 골격 | 3,864 | 4,506 |
| assay 수 | 583 | 861 |
| pChEMBL 중앙값 | 8.02 | 7.36 |
| 활성:비활성 비 | 8.9 : 1 | 4.6 : 1 |

**양쪽 모두 측정된 화합물 8,278개** (JAK1 집합의 80.7%, JAK2 집합의 66.3%).
pChEMBL 차이 중앙값 −0.40(JAK1 쪽이 더 강함), 1 log 이상 차이 29.3%.

→ 선택성 라벨을 8,278쌍으로 직접 만들 수 있다. TYK2를 안티타겟으로 쓸 경우
공통 화합물은 3,288개(55.5%)에 그쳐 이 축이 더 강하다.

## 6. 수용체 구조 — PDB 6N7A

| 검증 항목 | 결과 |
|---|---|
| PDB ID | [6N7A](https://www.rcsb.org/structure/6N7A) |
| 제목 | Structure of the human JAK1 kinase domain with compound 39 |
| 실험법 / 해상도 | X-ray / **1.33 Å** |
| 생물종 | Homo sapiens |
| UniProt 잔기 범위 | **854–1154** → JH1 **키나아제 도메인**(ATP 자리). JH2 유사키나아제 도메인 아님 |
| 변이 | **none_reported** → 야생형(WT) |
| 사슬 | A, B |
| 공결정 리간드 | **KEV**, 397 Da, 사슬 A·B 모두 |
| 경쟁 헤테로 그룹 | 없음 (250 Da 이상 리간드가 KEV 단 하나) |

### 선정 이유

2.0 Å 이하 후보 12개 중 **해상도가 가장 높고(1.33 Å), 변이가 없으며, 약물 크기 리간드가
정확히 하나**다. 리간드가 하나뿐이라 `--autobox_ligand` 기준이 모호하지 않다.

**백업 구조: [6N77](https://www.rcsb.org/structure/6N77)** (1.64 Å, 동일 854–1154 WT 구성,
리간드 KEJ 383 Da). 재도킹 검증을 두 구조에서 교차 확인할 때 사용한다.

후보 전체 목록과 각 구조의 변이·잔기 범위·리간드는
`experiment/target_audit/JAK1_receptor_candidates.csv`에 있다.

## 7. 다음 단계에서 지켜야 할 것

- 도킹 전 **6N7A에서 KEV를 분리 저장하고 수용체에서 제거**한다. KEV의 실제 좌표가 탐색 상자 기준이다.
- **KEV 재도킹으로 원래 자세를 재현하는지 먼저 검증**한다(PDF 17장). 실패하면 6N77로 재시도한다.
- 활성 예측 모델은 scaffold 분리 평가를 쓴다. JAK1/JAK2 공통 화합물 8,278개가
  두 모델에 동시에 들어가므로, 분할을 화합물 단위가 아니라 **골격 단위로** 해야 누출이 없다.
- 예측된 pChEMBL은 모델 추정값이며 실험 결합력이나 임상 효능이 아니다.

## 8. 증거 파일

| 파일 | 내용 |
|---|---|
| `experiment/target_audit/target_candidates.csv` | 질병 5종 × 타겟 5종의 연관·활성·구조 비교 |
| `experiment/target_audit/target_comparison_TYK2_vs_JAK1.csv` | TYK2와 JAK1 데이터량 비교 |
| `experiment/target_audit/target_comparison_JAK1_vs_JAK2*.csv/json` | 선택성 축의 중복 측정 |
| `experiment/target_audit/JAK1_receptor_candidates.csv` | 구조 12개의 변이·도메인·리간드 |
| `experiment/activity_data/JAK1_activities.csv` | JAK1 학습 데이터 10,256개 |
| `experiment/activity_data/JAK2_activities.csv` | JAK2 학습 데이터 12,478개 |
