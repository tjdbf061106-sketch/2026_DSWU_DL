# 설정 파일 — 이 프로젝트는 쓰지 않았습니다

여기 있는 두 YAML 은 과제 지침서가 **권장 예시**로 든 구조를 따라 만들어 둔
빈 템플릿입니다. 지침서는 "이 구조의 `README.md`, `configs/`, `scripts/`와
세부 파일명은 권장 예시이며 실제 구현에 따라 조정할 수 있다" 고 적고 있고,
이 프로젝트는 조정하는 쪽을 골랐습니다.

**그래서 어떤 스크립트도 `configs/` 를 읽지 않습니다.** `project.local.yaml`
도 만들지 않았습니다. 설정이 사라진 것이 아니라 다른 곳에 있습니다.

| 찾는 것 | 실제 위치 |
|---|---|
| 임계값·시드·필터 기준 | 각 스크립트의 `argparse` 기본값 (`python -I scripts/XX.py --help`) |
| 실제로 쓰인 값의 기록 | `experiment/**/*_summary.json` 의 설정 필드 |
| 실행 환경 | `experiment/run_environment.json` |
| 입력 파일과 해시 | `experiment/inputs_manifest.csv` |
| 결정과 그 이유 | `docs/project_plan.md` |

값을 한곳에 모아 두면 스크립트가 실제로 무엇을 썼는지와 어긋날 수 있습니다.
그래서 **돌린 값을 산출물 옆에 같이 기록하는 쪽**을 택했습니다. 보고서의
수치를 되짚을 때 보는 것도 이 JSON 들입니다.
