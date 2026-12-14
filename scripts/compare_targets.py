"""Compare two candidate targets on the evidence that decides a screening project.

Measures training-data volume, scaffold diversity, class balance and the overlap
between the two compound sets. The overlap matters: if most compounds were
measured on both targets, a model for one target partly learns the other.

    python scripts/compare_targets.py TYK2 JAK1
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem.Scaffolds import MurckoScaffold

RDLogger.DisableLog("rdApp.*")


def load(directory: Path, label: str) -> list[dict]:
    with (directory / f"{label}_activities.csv").open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def profile(directory: Path, label: str) -> dict:
    rows = load(directory, label)
    summary = json.loads((directory / f"{label}_summary.json").read_text(encoding="utf-8"))
    scaffolds = set()
    for row in rows:
        mol = Chem.MolFromSmiles(row["canonical_smiles"])
        if mol is not None:
            scaffolds.add(Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(mol)))
    values = [float(r["pchembl_median"]) for r in rows]
    active = sum(1 for v in values if v >= 7.0)
    inactive = sum(1 for v in values if v < 6.0)
    return {
        "label": label,
        "target_chembl_id": summary["target_chembl_id"],
        "unique_compounds": len(rows),
        "unique_scaffolds": len(scaffolds),
        "scaffolds_per_compound": round(len(scaffolds) / len(rows), 3),
        "assays": summary["assays"],
        "pchembl_median": summary["pchembl_median_of_medians"],
        "pchembl_stdev": summary["pchembl_stdev"],
        "active_ge_7": active,
        "inactive_lt_6": inactive,
        "active_to_inactive_ratio": round(active / inactive, 1) if inactive else None,
        "_smiles": {r["canonical_smiles"]: float(r["pchembl_median"]) for r in rows},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", nargs=2)
    parser.add_argument("--data-dir", type=Path, default=Path("experiment/activity_data"))
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/target_audit"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    first, second = (profile(args.data_dir, label) for label in args.labels)
    shared = set(first["_smiles"]) & set(second["_smiles"])
    deltas = [second["_smiles"][s] - first["_smiles"][s] for s in shared]

    overlap = {
        "shared_compounds": len(shared),
        f"fraction_of_{first['label']}_also_in_{second['label']}": round(len(shared) / first["unique_compounds"], 3),
        f"fraction_of_{second['label']}_also_in_{first['label']}": round(len(shared) / second["unique_compounds"], 3),
        "median_pchembl_delta": round(statistics.median(deltas), 3) if deltas else None,
        "fraction_differing_over_1_log": round(sum(1 for d in deltas if abs(d) > 1) / len(deltas), 3) if deltas else None,
        "interpretation": "A high shared fraction means the two training sets are not independent; "
                          "a large delta fraction means selectivity is still learnable.",
    }

    for record in (first, second):
        record.pop("_smiles")
    pair = f"{first['label']}_vs_{second['label']}"
    out_csv = args.output_dir / f"target_comparison_{pair}.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(first))
        writer.writeheader(); writer.writerows([first, second])
    (args.output_dir / f"target_comparison_{pair}_overlap.json").write_text(
        json.dumps(overlap, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"targets": [first, second], "overlap": overlap}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
