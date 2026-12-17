"""Which of GNINA's outputs actually separates the controls.

GNINA writes four numbers per pose and they do not agree. Reading the wrong
one turns a docking run that worked into a docking run that failed: on this
set CNNaffinity puts the implausible controls within 0.2 of the licensed
drugs, while CNNscore puts them four tenths apart. The default in
14_read_docking_poses.py was CNNaffinity, so the first reading of these
results said the docking had not filtered anything.

The negative controls are what makes the question answerable. Ranking by a
score nobody checked would have produced a shortlist and no way to know it
was noise.

python -I scripts/20_compare_docking_scores.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

RDLogger.DisableLog("rdApp.*")
REPO = Path(__file__).resolve().parent.parent

# True 면 큰 값이 결합이 강하다는 뜻입니다.
SCORES = {
    "CNNscore": (True, "포즈가 결합 포즈일 확률 (0~1)"),
    "CNN_VS": (True, "CNNscore x CNNaffinity, 가상 스크리닝용"),
    "CNNaffinity": (True, "예측 결합 친화도 (pK 단위)"),
    "minimizedAffinity": (False, "Vina 점수 (kcal/mol)"),
}

ROLES = ("positive_approved", "positive_known",
         "negative_implausible", "candidate")


def auc(positive: np.ndarray, negative: np.ndarray, higher: bool) -> float:
    """양성 하나와 음성 하나를 뽑았을 때 양성이 더 좋게 나올 확률.

    Mann-Whitney U 와 같은 값입니다. 0.5 는 동전 던지기, 1.0 은 완벽한 분리.
    """
    if len(positive) == 0 or len(negative) == 0:
        return float("nan")
    wins = sum((a > b) if higher else (a < b) for a in positive for b in negative)
    ties = sum(a == b for a in positive for b in negative)
    return (wins + 0.5 * ties) / (len(positive) * len(negative))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores",
                        default="experiment/docking/docking_scores_partial.csv")
    parser.add_argument("--set", default="experiment/docking/docking_set.csv")
    parser.add_argument("--output",
                        default="experiment/docking/score_comparison.json")
    args = parser.parse_args()

    frame = pd.read_csv(REPO / args.scores)
    # 포즈 리더가 이미 도킹 세트를 붙여둡니다. 그대로 합치면 열 이름이
    # canonical_smiles_x 와 _y 로 갈라지고, 둘 다 찾는 이름이 아닙니다.
    if "canonical_smiles" not in frame.columns:
        molecules = pd.read_csv(REPO / args.set)[["chembl_id", "canonical_smiles"]]
        frame = frame.merge(molecules, on="chembl_id", how="left")
    if "canonical_smiles" not in frame.columns:
        raise SystemExit("도킹 세트에서 SMILES 를 붙이지 못했습니다.")

    heavy = []
    for smiles in frame["canonical_smiles"]:
        mol = Chem.MolFromSmiles(smiles) if isinstance(smiles, str) else None
        heavy.append(mol.GetNumHeavyAtoms() if mol else np.nan)
    frame["heavy_atoms"] = heavy

    known = frame["role"] == "positive_known"
    implausible = frame["role"] == "negative_implausible"

    report = {"docked": int(len(frame)),
              "counts": {r: int((frame["role"] == r).sum()) for r in ROLES},
              "scores": {}}

    print(f"도킹된 분자 {len(frame)}개\n")
    header = f"  {'점수':<20} {'AUC':>6}  {'크기 상관':>8}   설명"
    print(header)
    print("  " + "-" * (len(header) - 2))

    for name, (higher, note) in SCORES.items():
        if name not in frame.columns:
            continue
        separation = auc(frame.loc[known, name].dropna().to_numpy(),
                         frame.loc[implausible, name].dropna().to_numpy(),
                         higher)
        usable = frame.dropna(subset=[name, "heavy_atoms"])
        size_r = float(np.corrcoef(usable["heavy_atoms"], usable[name])[0, 1])
        print(f"  {name:<20} {separation:>6.3f}  {size_r:>+8.3f}   {note}")

        report["scores"][name] = {
            "higher_is_stronger": higher, "auc_known_vs_implausible":
                round(separation, 4), "correlation_with_heavy_atoms":
                round(size_r, 4),
            "by_role": {
                role: {"n": int((frame["role"] == role).sum()),
                       "median": round(float(frame.loc[frame["role"] == role,
                                                       name].median()), 3)}
                for role in ROLES if (frame["role"] == role).any()},
        }

    print("\n  AUC 는 양성 대조군과 음성 대조군을 하나씩 뽑았을 때")
    print("  양성이 더 좋게 나올 확률입니다. 0.5 는 전혀 구분하지 못한다는 뜻.")

    best = max(report["scores"],
               key=lambda n: report["scores"][n]["auc_known_vs_implausible"])
    report["best_separating_score"] = best
    print(f"\n  대조군을 가장 잘 가르는 점수: {best}")

    out = REPO / args.output
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"  저장  {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
