"""How far each shortlisted compound sits from anything the model learned from.

The activity model was fitted on compounds someone had already measured against
JAK1.  Asked about an arbitrary library compound it still returns a number, and
that number carries no warning when the compound resembles nothing in the
training set.  This is the standard check for that: the Tanimoto similarity
between a candidate and its nearest training neighbour, on the same Morgan
fingerprint the model itself consumes.

It is a measure of whether the prediction is interpolation or extrapolation,
not of whether the compound is any good.  A low score means the model is
guessing; it does not mean the compound is inactive.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdFingerprintGenerator

RDLogger.DisableLog("rdApp.*")
REPO = Path(__file__).resolve().parent.parent

# Same settings the activity model was trained with, so "near" here means near
# in the space the model actually sees.
RADIUS = 2
FP_BITS = 2048


def fingerprints(smiles_list):
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=RADIUS, fpSize=FP_BITS)
    out, kept = [], []
    for index, smiles in enumerate(smiles_list):
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            continue
        out.append(gen.GetFingerprint(mol))
        kept.append(index)
    return out, kept


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates",
                        default="experiment/screening_full/admet_predictions.csv")
    parser.add_argument("--training",
                        default="experiment/activity_data/JAK1_activities.csv")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("experiment/screening_full"))
    parser.add_argument("--smiles-column", default="canonical_smiles")
    parser.add_argument("--near-threshold", type=float, default=0.40,
                        help="similarity below which a prediction is called "
                             "an extrapolation")
    parser.add_argument("--anti-target-training",
                        default="experiment/activity_data/JAK2_activities.csv",
                        help="so compounds the anti-target model memorised are "
                             "marked too")
    args = parser.parse_args()

    candidates = pd.read_csv(REPO / args.candidates)
    training = pd.read_csv(REPO / args.training)

    train_column = args.smiles_column
    if train_column not in training.columns:
        for guess in ("canonical_smiles", "smiles", "SMILES"):
            if guess in training.columns:
                train_column = guess
                break
        else:
            raise SystemExit(f"no SMILES column in {args.training}: "
                             f"{list(training.columns)}")

    print(f"학습 집합  {len(training):,}개   후보  {len(candidates):,}개")

    train_fps, _ = fingerprints(training[train_column])
    cand_fps, cand_rows = fingerprints(candidates[args.smiles_column])
    print(f"지문 생성  학습 {len(train_fps):,}  후보 {len(cand_fps):,}")

    nearest = np.full(len(candidates), np.nan)
    for position, fp in zip(cand_rows, cand_fps):
        sims = DataStructs.BulkTanimotoSimilarity(fp, train_fps)
        nearest[position] = max(sims)

    candidates["nearest_training_tanimoto"] = np.round(nearest, 4)
    candidates["extrapolated"] = candidates["nearest_training_tanimoto"] < args.near_threshold

    # The library we screened is the one the training labels came from, so some
    # of the shortlist is compounds the model was fitted on. Their scores are
    # recall, not prediction, and the two must not be read as one result.
    seen = set(training["chembl_id"]) if "chembl_id" in training.columns else set()
    anti_path = REPO / args.anti_target_training
    if anti_path.exists():
        anti = pd.read_csv(anti_path)
        if "chembl_id" in anti.columns:
            seen |= set(anti["chembl_id"])
    candidates["in_training"] = candidates["chembl_id"].isin(seen)

    # Where a shortlisted compound has measurements on both targets, the
    # ranking can be checked against them -- on compounds the model was trained
    # on, so this tests the machinery end to end, not whether it generalises.
    measured = None
    if "chembl_id" in training.columns and "pchembl_median" in training.columns:
        left = training[["chembl_id", "pchembl_median"]].rename(
            columns={"pchembl_median": "measured_primary"})
        joined = candidates.merge(left, on="chembl_id")
        if anti_path.exists():
            anti = pd.read_csv(anti_path)
            if {"chembl_id", "pchembl_median"} <= set(anti.columns):
                right = anti[["chembl_id", "pchembl_median"]].rename(
                    columns={"pchembl_median": "measured_anti"})
                joined = joined.merge(right, on="chembl_id")
                if len(joined) > 3:
                    joined["measured_selectivity"] = (
                        joined["measured_primary"] - joined["measured_anti"])
                    selective = int((joined["measured_selectivity"] > 0).sum())
                    tenfold = int((joined["measured_selectivity"] > 1).sum())
                    measured = {
                        "compounds_with_both_measurements": int(len(joined)),
                        "pearson_selectivity": round(float(np.corrcoef(
                            joined["selectivity"],
                            joined["measured_selectivity"])[0, 1]), 3),
                        "mae_selectivity": round(float(np.abs(
                            joined["selectivity"]
                            - joined["measured_selectivity"]).mean()), 3),
                        "measured_selective": selective,
                        "measured_selective_percent": round(
                            selective / len(joined) * 100, 1),
                        "measured_tenfold_selective": tenfold,
                        "caveat": ("these compounds carry training labels, so "
                                   "this checks the ranking machinery, not "
                                   "whether the model generalises"),
                    }

    output = (REPO / args.output_dir / "final_candidates.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    candidates.to_csv(output, index=False, encoding="utf-8")

    def band(frame):
        values = frame["nearest_training_tanimoto"].dropna()
        return {
            "compounds": int(len(frame)),
            "median": round(float(values.median()), 4),
            "p10": round(float(values.quantile(0.10)), 4),
            "extrapolated": int(frame["extrapolated"].sum()),
            "extrapolated_percent": round(float(frame["extrapolated"].mean() * 100), 1),
        }

    slices = {
        "top_100": band(candidates.head(100)),
        "top_500": band(candidates.head(500)),
        "all": band(candidates),
        "admet_clear": band(candidates[candidates["admet_flags"] == 0])
        if "admet_flags" in candidates.columns else None,
    }

    summary = {
        "computed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method": (f"Tanimoto to the nearest training compound, Morgan radius "
                   f"{RADIUS} / {FP_BITS} bits -- the model's own features"),
        "near_threshold": args.near_threshold,
        "training_set": {"file": args.training, "compounds": len(training)},
        "slices": slices,
        "training_compounds_in_shortlist": {
            "count": int(candidates["in_training"].sum()),
            "percent": round(float(candidates["in_training"].mean() * 100), 1),
            "in_top_100": int(candidates.head(100)["in_training"].sum()),
            "note": ("recalled, not discovered -- report them apart from the "
                     "novel candidates"),
        },
        "retrospective_check": measured,
        "note": ("A low similarity means the prediction is an extrapolation and "
                 "should not be trusted on its own; it is not evidence the "
                 "compound is inactive. Docking is the independent check."),
        "output": str(output.relative_to(REPO)).replace("\\", "/"),
    }
    (REPO / args.output_dir / "applicability_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print()
    print(f"  {'구간':14} {'개수':>7} {'중앙 유사도':>11} {'하위10%':>9} "
          f"{'외삽(<%.2f)' % args.near_threshold:>14}")
    for name, s in slices.items():
        if s is None:
            continue
        print(f"  {name:14} {s['compounds']:>7,} {s['median']:>11.3f} "
              f"{s['p10']:>9.3f} {s['extrapolated']:>7,} ({s['extrapolated_percent']:>4.1f}%)")
    known = summary["training_compounds_in_shortlist"]
    print()
    print(f"  학습에 쓴 화합물이 후보에 섞인 수  {known['count']:,}개 "
          f"({known['percent']}%), 상위 100위 중 {known['in_top_100']}개")
    if measured:
        print(f"  그중 양쪽 실측값이 있는 {measured['compounds_with_both_measurements']}개: "
              f"실제로 JAK1 선택적인 것 {measured['measured_selective']}개 "
              f"({measured['measured_selective_percent']}%), "
              f"선택성 상관 r={measured['pearson_selectivity']}")
    print()
    print(f"  결과  {summary['output']}")


if __name__ == "__main__":
    main()
