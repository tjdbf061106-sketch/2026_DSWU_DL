"""Predict ADMET properties for the shortlist with ADMET-AI.

**Run this with the separate environment**, not the training one::

    .venv-admet/Scripts/python.exe -I scripts/10_predict_admet.py

ADMET-AI pins torch 2.5 and numpy 1.26.  Installing it beside the activity
models would downgrade both and quietly change the numbers those models were
recorded with, so it lives in `.venv-admet` and is run as a separate step that
exchanges CSV files with the rest of the pipeline.

The predictions are not used to delete compounds.  Each rule below is a
published model's estimate, and a shortlist narrowed by a dozen such estimates
in series keeps only the compounds that every model happened to like, which is
a different thing from the compounds most likely to work.  Each rule raises a
flag instead, the flags are counted, and the ranking puts a compound's
predicted selectivity first and its flag count second -- so a strong candidate
with one concern still reaches the docking stage, carrying the concern with it.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Each rule: (endpoint, direction, percentile cut, why it is here).
#
# The cut is a percentile against DrugBank's approved drugs, which ADMET-AI
# ships and computes alongside every prediction. An absolute 0.5 on a
# classification output looked like the obvious threshold and was not: run
# against the nine approved JAK inhibitors it flagged 93% of them on DILI and
# 73% on BBB, and none of them came through clean. A threshold that rejects the
# drugs people are already taking for this disease is measuring the chemical
# class, not the compound. The co-crystal ligand of our own structure sits at
# BBB 0.718 -- the 48th percentile, squarely typical.
#
# "lower"/"higher" says which end is desirable; a compound is flagged when it
# is worse than FLAG_PERCENTILE of approved drugs on that endpoint.
FLAG_PERCENTILE = 90.0

RULES = [
    ("hERG", "lower",
     "hERG 차단은 QT 연장·부정맥 위험."),
    ("DILI", "lower",
     "약물유발 간손상. JAK 억제제는 간수치 모니터링이 필요한 계열."),
    ("AMES", "lower",
     "변이원성. 양성이면 개발 초기에 탈락하는 항목."),
    ("Carcinogens_Lagunin", "lower",
     "발암성 예측."),
    ("ClinTox", "lower",
     "임상 독성으로 중단된 약물과의 유사성."),
    ("Bioavailability_Ma", "higher",
     "경구 생체이용률. 류마티스관절염은 경구 투여가 표준."),
    ("HIA_Hou", "higher",
     "장관 흡수."),
    ("Solubility_AqSolDB", "higher",
     "수용해도. 낮으면 제형화가 어렵다."),
    ("BBB_Martins", "lower",
     "뇌혈관장벽 투과. 말초 표적이라 중추 노출은 이득 없이 위험만 더한다."),
    ("CYP3A4_Veith", "lower",
     "CYP3A4 저해는 병용약물 상호작용을 만든다."),
    ("CYP2D6_Veith", "lower",
     "CYP2D6 저해. 위와 같은 이유."),
]

PERCENTILE_SUFFIX = "_drugbank_approved_percentile"


def is_flagged(percentile: float, direction: str, cut: float) -> bool:
    """True when the compound is worse than `cut` percent of approved drugs."""
    return percentile >= cut if direction == "lower" else percentile <= (100.0 - cut)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates",
                        default="experiment/screening_full/selectivity_shortlist.csv")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("experiment/screening_full"))
    parser.add_argument("--smiles-column", default="canonical_smiles")
    parser.add_argument("--id-column", default="chembl_id")
    parser.add_argument("--rank-column", default="selectivity")
    parser.add_argument("--num-workers", type=int, default=0,
                        help="0 keeps ADMET-AI single-process; this machine has "
                             "little spare memory and the gain is small")
    parser.add_argument("--flag-percentile", type=float, default=FLAG_PERCENTILE,
                        help="flag an endpoint when the compound is worse than "
                             "this percent of DrugBank's approved drugs")
    parser.add_argument("--max-flags", type=int, default=2,
                        help="how many flags a compound may carry and still be "
                             "called clear in the summary")
    args = parser.parse_args()

    os.environ.setdefault("OMP_NUM_THREADS", "4")

    import pandas as pd
    try:
        from admet_ai import ADMETModel
        import importlib.metadata as metadata
        version = metadata.version("admet-ai")
    except ImportError:
        raise SystemExit(
            "admet_ai is not importable.\n"
            "  This script runs in the separate environment:\n"
            "    .venv-admet/Scripts/python.exe -I scripts/10_predict_admet.py")

    candidates_path = (REPO / args.candidates).resolve()
    out_dir = (REPO / args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    table = pd.read_csv(candidates_path)
    smiles = table[args.smiles_column].tolist()
    print(f"후보      {candidates_path.name}  {len(smiles):,}개")
    print(f"ADMET-AI  {version}")

    started = time.perf_counter()
    # DrugBank's approved drugs ship with the package and are what the
    # percentile columns are measured against; leaving the default in place is
    # the whole basis of the flagging rules below.
    model = ADMETModel(num_workers=args.num_workers)
    load_seconds = time.perf_counter() - started

    started = time.perf_counter()
    predictions = model.predict(smiles=smiles)
    predict_seconds = time.perf_counter() - started
    predictions = predictions.reset_index(drop=True)

    merged = pd.concat([table.reset_index(drop=True), predictions], axis=1)

    needed = [name for name, _, _ in RULES]
    needed += [name + PERCENTILE_SUFFIX for name, _, _ in RULES]
    missing = [c for c in needed if c not in merged.columns]
    if missing:
        raise SystemExit(
            f"ADMET-AI did not return: {missing}\n"
            "  The percentile columns need the bundled DrugBank reference; do "
            "not pass drugbank_path=None.")

    flag_columns = []
    for name, direction, _ in RULES:
        column = f"flag_{name}"
        merged[column] = merged[name + PERCENTILE_SUFFIX].apply(
            lambda v, d=direction: is_flagged(float(v), d, args.flag_percentile))
        flag_columns.append(column)
    merged["admet_flags"] = merged[flag_columns].sum(axis=1)

    # Selectivity first, flags as the tie-break: a compound is shortlisted for
    # what it is predicted to do, and its liabilities travel with it rather
    # than silently removing it.
    merged = merged.sort_values(
        [args.rank_column, "admet_flags"], ascending=[False, True]
    ).reset_index(drop=True)
    merged.insert(0, "final_rank", range(1, len(merged) + 1))

    output_path = out_dir / "admet_predictions.csv"
    merged.to_csv(output_path, index=False, encoding="utf-8")

    rule_summary = []
    for name, direction, why in RULES:
        failed = int(merged[f"flag_{name}"].sum())
        rule_summary.append({
            "endpoint": name, "direction": direction,
            "flag_percentile": args.flag_percentile,
            "median_prediction": round(float(merged[name].median()), 4),
            "median_percentile": round(
                float(merged[name + PERCENTILE_SUFFIX].median()), 1),
            "flagged": failed,
            "flagged_share_percent": round(failed / len(merged) * 100, 1),
            "rationale": why,
        })

    distribution = merged["admet_flags"].value_counts().sort_index()
    clear = int((merged["admet_flags"] <= args.max_flags).sum())

    summary = {
        "predicted_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": {"name": "ADMET-AI", "version": version,
                 "environment": ".venv-admet (torch 2.5, numpy 1.26)",
                 "note": "kept apart from the training environment on purpose"},
        "input": {"file": str(args.candidates).replace("\\", "/"),
                  "compounds": len(smiles)},
        "endpoints_returned": int(predictions.shape[1]),
        "flag_rule": (f"worse than {args.flag_percentile:.0f}% of DrugBank "
                      f"approved drugs on that endpoint"),
        "rules": rule_summary,
        "flag_distribution": {str(k): int(v) for k, v in distribution.items()},
        "counts": {
            "compounds": len(merged),
            f"flags_at_most_{args.max_flags}": clear,
            "no_flags": int((merged["admet_flags"] == 0).sum()),
        },
        "timings": {
            "model_load_seconds": round(load_seconds, 1),
            "prediction_seconds": round(predict_seconds, 1),
            "molecules_per_second": round(len(smiles) / predict_seconds, 2),
        },
        "output": str(output_path.relative_to(REPO)).replace("\\", "/"),
        "note": ("ADMET values are model predictions, not measurements. Flags "
                 "mark compounds to examine, not compounds known to be unsafe."),
    }
    summary_path = out_dir / "admet_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")

    print(f"예측      {len(smiles):,}개  ({predict_seconds:.0f}초, "
          f"초당 {len(smiles)/predict_seconds:.1f}개)  지표 {predictions.shape[1]}개")
    print()
    print(f"  기준: 승인 약물의 {args.flag_percentile:.0f}%보다 나쁘면 경고")
    print(f"  {'지표':28} {'방향':6} {'중앙 예측':>10} {'중앙 백분위':>11}  {'경고':>7}")
    for rule in rule_summary:
        print(f"  {rule['endpoint']:28} {rule['direction']:6} "
              f"{rule['median_prediction']:>10.3f} {rule['median_percentile']:>11.1f}"
              f"  {rule['flagged']:>5,} ({rule['flagged_share_percent']:>4.1f}%)")
    print()
    print(f"  경고 0개          {summary['counts']['no_flags']:,}개")
    print(f"  경고 {args.max_flags}개 이하     {clear:,}개")
    print(f"  결과              {summary['output']}")


if __name__ == "__main__":
    main()
