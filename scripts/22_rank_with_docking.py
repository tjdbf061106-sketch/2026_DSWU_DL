"""Re-rank the candidates once docking has scored all of them.

Chapters 5 and 7 rank by a ligand-only model: it never sees the receptor, so
a molecule that merely resembles the training actives scores well. Docking
asks the other question — will this shape sit in this pocket — and chapter 8
showed CNNscore separates the controls (AUC 0.91) while the affinity terms do
not.

Two rankings that disagree are the point, not a problem to average away. This
script reports the disagreement as a rank correlation, then keeps the
candidates that both agree on: ranked high by the ligand model AND scoring at
or above the licensed drugs under docking. Nothing is averaged into a single
made-up number, because the two scores are not on one scale.

python -I scripts/22_rank_with_docking.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem.Scaffolds import MurckoScaffold

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

RDLogger.DisableLog("rdApp.*")
REPO = Path(__file__).resolve().parent.parent


def spearman(a: pd.Series, b: pd.Series) -> float:
    """순위끼리의 상관. 값의 크기가 아니라 순서만 비교합니다."""
    return float(a.rank().corr(b.rank()))


def framework(smiles: str) -> str | None:
    """원자 종류와 결합 차수를 지운 고리 뼈대.

    입체이성질체와 유사체를 한 덩어리로 묶습니다. 9장에서 6~10위가 같은
    분자의 입체이성질체 다섯 개였던 것이 이것을 쓰는 이유입니다.
    """
    molecule = Chem.MolFromSmiles(smiles)
    if molecule is None:
        return None
    scaffold = MurckoScaffold.GetScaffoldForMol(molecule)
    try:
        return Chem.MolToSmiles(MurckoScaffold.MakeScaffoldGeneric(scaffold))
    except Exception:
        return Chem.MolToSmiles(scaffold)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores",
                        default="experiment/docking/docking_scores_partial.csv")
    parser.add_argument("--candidates",
                        default="experiment/screening_full/final_candidates.csv")
    parser.add_argument("--comparison",
                        default="experiment/docking/score_comparison.json")
    parser.add_argument("--top", type=int, default=10,
                        help="뼈대가 서로 다른 상위 몇 개를 표로 낼지")
    parser.add_argument("--out-csv",
                        default="experiment/docking/candidates_ranked_by_docking.csv")
    parser.add_argument("--out-json",
                        default="experiment/docking/docking_rank_summary.json")
    args = parser.parse_args()

    docked = pd.read_csv(REPO / args.scores)
    candidates = docked[docked["role"] == "candidate"].copy()
    if candidates.empty:
        raise SystemExit(f"{args.scores} 에 후보가 없습니다. 14 번을 먼저 돌리십시오.")

    columns = ["chembl_id", "final_rank", "pred_JAK1", "pred_JAK2", "selectivity",
               "in_training", "extrapolated", "nearest_training_tanimoto",
               "admet_flags"]
    screen = pd.read_csv(REPO / args.candidates)[columns]
    merged = candidates.merge(screen, on="chembl_id", how="left")

    missing = int(merged["final_rank"].isna().sum())
    if missing:
        raise SystemExit(f"후보 {missing}개가 {args.candidates} 에 없습니다.")

    # 대조군이 정한 기준선입니다. 임의로 고른 숫자가 아니라, 이 수용체에서
    # 허가된 JAK 억제제가 실제로 받은 점수입니다.
    comparison = json.loads((REPO / args.comparison).read_text(encoding="utf-8"))
    by_role = comparison["scores"]["CNNscore"]["by_role"]
    approved = by_role["positive_approved"]["median"]
    known = by_role["positive_known"]["median"]
    implausible = by_role["negative_implausible"]["median"]

    agreement = spearman(-merged["final_rank"], merged["CNNscore"])

    merged = merged.sort_values("CNNscore", ascending=False)
    merged["docking_rank"] = range(1, len(merged) + 1)
    merged["framework"] = merged["canonical_smiles"].apply(framework)

    passes = merged[merged["CNNscore"] >= approved]
    # 뼈대가 같은 것은 가장 높은 것 하나만 남깁니다.
    distinct = passes.drop_duplicates(subset="framework", keep="first")

    print(f"도킹된 후보 {len(merged)}개")
    print(f"\n리간드 모델 순위와 CNNscore 의 순위 상관  {agreement:+.3f}")
    print("  0 에 가까우면 두 방법이 서로 다른 것을 보고 있다는 뜻입니다.")

    print(f"\n대조군이 정한 기준선   승인 약물 중앙값 {approved:.3f}"
          f" / 실측 활성 {known:.3f} / 이상한 구조 {implausible:.3f}")
    for label, cut in (("승인 약물 중앙값 이상", approved),
                       ("실측 활성 중앙값 이상", known),
                       ("이상한 구조 중앙값 이하", None)):
        if cut is None:
            count = int((merged["CNNscore"] <= implausible).sum())
        else:
            count = int((merged["CNNscore"] >= cut).sum())
        print(f"  {label:<22} {count:>3}개 ({count / len(merged):.1%})")

    print(f"\n승인 약물 수준({approved:.3f}) 이상이면서 뼈대가 서로 다른 "
          f"상위 {args.top}개")
    print(f"  {'도킹':>4} {'모델':>5} {'CNNscore':>9} {'선택성':>6} "
          f"{'학습포함':>8} {'외삽':>5}  ChEMBL ID")
    for _, row in distinct.head(args.top).iterrows():
        print(f"  {row['docking_rank']:>4} {int(row['final_rank']):>5} "
              f"{row['CNNscore']:>9.3f} {row['selectivity']:>6.2f} "
              f"{'예' if row['in_training'] else '아니오':>8} "
              f"{'예' if row['extrapolated'] else '아니오':>5}  {row['chembl_id']}")

    keep = ["docking_rank", "chembl_id", "CNNscore", "CNNaffinity", "CNN_VS",
            "minimizedAffinity", "final_rank", "pred_JAK1", "pred_JAK2",
            "selectivity", "in_training", "extrapolated",
            "nearest_training_tanimoto", "admet_flags", "framework",
            "canonical_smiles"]
    merged[keep].to_csv(REPO / args.out_csv, index=False)

    summary = {
        "docked_candidates": len(merged),
        "rank_agreement_spearman": round(agreement, 4),
        "control_thresholds": {"positive_approved_median": approved,
                               "positive_known_median": known,
                               "negative_implausible_median": implausible},
        "counts": {
            "at_or_above_approved_median": int((merged["CNNscore"] >= approved).sum()),
            "at_or_above_known_median": int((merged["CNNscore"] >= known).sum()),
            "at_or_below_implausible_median": int((merged["CNNscore"] <= implausible).sum()),
            "distinct_frameworks_above_approved": int(distinct["framework"].nunique()),
        },
        "top": [
            {"docking_rank": int(row["docking_rank"]),
             "chembl_id": row["chembl_id"],
             "final_rank": int(row["final_rank"]),
             "CNNscore": round(float(row["CNNscore"]), 4),
             "selectivity": round(float(row["selectivity"]), 3),
             "pred_JAK1": round(float(row["pred_JAK1"]), 3),
             "in_training": bool(row["in_training"]),
             "extrapolated": bool(row["extrapolated"]),
             "admet_flags": int(row["admet_flags"])}
            for _, row in distinct.head(args.top).iterrows()
        ],
        "sources": {"scores": args.scores, "candidates": args.candidates},
    }
    (REPO / args.out_json).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n  저장  {args.out_csv}")
    print(f"  저장  {args.out_json}")


if __name__ == "__main__":
    main()
