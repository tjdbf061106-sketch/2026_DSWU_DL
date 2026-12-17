"""Read a docking pose file that may be incomplete, and compare the roles.

GNINA writes poses as it goes, so a run cut short still leaves every ligand it
finished on disk. The docking script only parses that file after the process
exits, which means an interrupted run throws away work that was already done.
This reads the file directly, stops cleanly at the last whole molecule, and
reports how far the run got.

It matters because of the order the ligands were docked in: the controls come
first. The question this docking exists to answer -- whether a physics-based
score separates the implausible compounds the ligand model liked from the
drugs that are actually licensed -- is settled by the first 79 ligands. A run
that reached only those is still worth reading.

    python -I scripts/14_read_docking_poses.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from rdkit import Chem, RDLogger

# Windows 콘솔은 cp949 로 열립니다. 한국어는 통과하지만 em dash 같은 기호에서
# UnicodeEncodeError 로 죽습니다. 결과 파일을 모두 쓴 뒤 마지막 한 줄을 찍다가
# 죽으면, 성공한 실행이 실패한 것처럼 보입니다.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

RDLogger.DisableLog("rdApp.*")
REPO = Path(__file__).resolve().parent.parent

POSE_PROPERTIES = ("CNNscore", "CNNaffinity", "minimizedAffinity",
                   "CNN_VS", "minimizedRMSD")

ROLE_ORDER = ["positive_approved", "positive_known",
              "negative_implausible", "candidate"]

ROLE_LABEL = {
    "positive_approved": "승인 JAK 억제제",
    "positive_known": "실측 선택성 확인",
    "negative_implausible": "이상한 구조 (음성 대조군)",
    "candidate": "신규 후보",
}


def whole_molecules(path: Path) -> str:
    """The file truncated to its last complete record.

    A killed writer leaves a partial final molecule. RDKit would report that
    as a parse failure and, depending on the reader, discard what came before
    it, so the tail is cut here instead.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    end = text.rfind("$$$$")
    return text[:end + 4] + "\n" if end != -1 else ""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poses", nargs="+",
                        default=["experiment/docking/docking_set_poses.sdf"],
                        help="one or more pose files; a run split in two by a "
                             "time limit is read back as one set")
    parser.add_argument("--roles",
                        default="experiment/docking/docking_set.csv")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("experiment/docking"))
    # CNNaffinity 가 기본값이었습니다. 음성 대조군과 양성 대조군을 거의
    # 가르지 못하고(AUC 0.667), 분자가 클수록 높아집니다(r = +0.25). 음성
    # 대조군에 거대고리가 많아 바로 그 편향에 걸립니다. CNNscore 는 포즈가
    # 결합 포즈일 확률이고 AUC 0.920 입니다.
    # scripts/20_compare_docking_scores.py 가 네 점수를 다 비교합니다.
    parser.add_argument("--score", default="CNNscore",
                        help="higher is a stronger predicted bind; "
                             "CNNscore separates the controls, CNNaffinity "
                             "does not (see 20_compare_docking_scores.py)")
    args = parser.parse_args()

    found = [REPO / p for p in args.poses if (REPO / p).exists()]
    if not found:
        raise SystemExit(f"포즈 파일이 없습니다: {args.poses}")
    for path in found:
        print(f"읽음  {path.relative_to(REPO).as_posix()}")

    roles = pd.read_csv(REPO / args.roles)
    expected = len(roles)

    best: dict[str, dict] = {}
    poses_read = 0
    for path in found:
        supplier = Chem.SDMolSupplier()
        supplier.SetData(whole_molecules(path), sanitize=False, removeHs=False)
        for mol in supplier:
            if mol is None:
                continue
            poses_read += 1
            name = mol.GetProp("_Name") if mol.HasProp("_Name") else "unnamed"
            row = {"chembl_id": name}
            for prop in POSE_PROPERTIES:
                if mol.HasProp(prop):
                    try:
                        row[prop] = float(mol.GetProp(prop))
                    except ValueError:
                        pass
            key = row.get(args.score)
            if key is None:
                continue
            current = best.get(name)
            if current is None or key > current.get(args.score, float("-inf")):
                best[name] = row

    if not best:
        raise SystemExit("읽을 수 있는 포즈가 없습니다. 아직 아무것도 "
                         "기록되지 않았거나 파일이 손상됐습니다.")

    scores = pd.DataFrame(best.values())
    merged = scores.merge(roles, on="chembl_id", how="left")
    merged = merged.sort_values(args.score, ascending=False)

    out_dir = REPO / args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    merged.to_csv(out_dir / "docking_scores_partial.csv",
                  index=False, encoding="utf-8")

    done = len(best)
    complete = done >= expected

    by_role = {}
    for role in ROLE_ORDER:
        values = merged.loc[merged["role"] == role, args.score].dropna()
        planned = int((roles["role"] == role).sum())
        if len(values) == 0:
            by_role[role] = {"docked": 0, "planned": planned}
            continue
        by_role[role] = {
            "docked": int(len(values)), "planned": planned,
            "median": round(float(values.median()), 3),
            "p90": round(float(values.quantile(0.9)), 3),
            "max": round(float(values.max()), 3),
        }

    summary = {
        "read_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "poses_files": [p.relative_to(REPO).as_posix() for p in found],
        "complete": complete,
        "ligands_docked": done,
        "ligands_planned": expected,
        "poses_read": poses_read,
        "score": args.score,
        "by_role": by_role,
        "controls_complete": all(
            by_role[r]["docked"] >= by_role[r]["planned"]
            for r in ROLE_ORDER[:3]),
        "note": ("Read the four roles against each other. If the implausible "
                 "controls score like the approved drugs, docking did not "
                 "filter and the shortlist rests on the ligand model alone."),
    }
    (out_dir / "docking_partial_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")

    state = "완료" if complete else "중간 결과"
    print(f"{state}  —  {done:,} / {expected:,} 개 도킹됨  (포즈 {poses_read:,}개)")
    print(f"대조군 79개 완료 여부: {'예' if summary['controls_complete'] else '아니오'}")
    print()
    print(f"{args.score} — 높을수록 강한 결합 예측")
    print(f"  {'역할':28} {'도킹':>9} {'중앙':>8} {'상위10%':>8} {'최대':>8}")
    for role in ROLE_ORDER:
        info = by_role[role]
        if not info["docked"]:
            print(f"  {ROLE_LABEL[role]:28} {0:>4}/{info['planned']:<4} "
                  f"{'아직':>8}")
            continue
        print(f"  {ROLE_LABEL[role]:28} {info['docked']:>4}/{info['planned']:<4} "
              f"{info['median']:>8.2f} {info['p90']:>8.2f} {info['max']:>8.2f}")
    print()
    print(f"  저장  experiment/docking/docking_scores_partial.csv")


if __name__ == "__main__":
    main()
