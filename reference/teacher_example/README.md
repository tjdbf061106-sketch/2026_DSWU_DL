# 수업 예제 ZIP 분리 기록

원본: 수업에서 받은 `기말프로젝트_예제.zip` (2026-11-23 확인, 다른 PC).

ZIP에는 `screen.py`, `predict.py`, Delaney solubility 학습 데이터, 그리고 예시
`experiment/`·`report/`가 들어 있다. 이 저장소에는 예제의 **코드 구조와 검증
규칙만** 반영했다. ZIP 내부의 수치·이미지·DOCX/PDF는 본 프로젝트의 실제 결과가
아니므로 복사하거나 보고서 근거로 사용하지 않는다.

수업 예제와 달라진 실행 설계:

- scaffold당 대표를 1개가 아니라 기본 2개로 선택한다.
- 입력 ZIP을 스트리밍 처리하며 SHA-256 고정 키로 512개를 뽑는다.
- 모든 거절 사유와 대표 ID를 `audit.csv`에 남긴다.
- solubility MLP는 `teaching_baseline_esol_mlp`로 명시하여 target QSAR과 구분한다.
- 실제 target, ADMET, GNINA 결과가 없으면 `screening-report` Skill이 최종 보고서 작성을 중단한다.
