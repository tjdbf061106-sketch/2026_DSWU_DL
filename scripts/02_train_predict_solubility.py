"""Run the course ESOL-style MLP baseline on screened representatives.

The result is a solubility teaching baseline, not a target-activity model and
not a clinical ADMET conclusion. The target QSAR must be trained separately.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from rdkit import Chem
from rdkit.Chem import Descriptors
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler


def features(smiles: str):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return [Descriptors.MolWt(mol), Descriptors.MolLogP(mol), Descriptors.NumHDonors(mol),
            Descriptors.NumHAcceptors(mol), Descriptors.TPSA(mol), Descriptors.NumRotatableBonds(mol)]


def column(rows, alternatives):
    for name in alternatives:
        if name in rows[0]:
            return name
    raise ValueError(f"Expected one of {alternatives}; found {list(rows[0])}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training_data", type=Path, help="Delaney CSV included with the class example")
    parser.add_argument("representatives", type=Path, help="01_screen_library.py representatives.csv")
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/screening"))
    parser.add_argument("--threshold", type=float, default=-4.0, help="Keep predicted logS >= threshold")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    with args.training_data.open(encoding="utf-8", newline="") as handle:
        train_rows = list(csv.DictReader(handle))
    smiles_col = column(train_rows, ("smiles", "SMILES"))
    target_col = column(train_rows, ("measured log solubility in mols per litre", "logS", "solubility"))
    usable = [(features(row[smiles_col]), float(row[target_col]), row[smiles_col]) for row in train_rows]
    usable = [row for row in usable if row[0] is not None]
    x = np.asarray([row[0] for row in usable]); y = np.asarray([row[1] for row in usable])
    groups = [Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(Chem.MolFromSmiles(row[2]))) for row in usable]
    split = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=13)
    train_idx, test_idx = next(split.split(x, y, groups))
    scaler = StandardScaler().fit(x[train_idx])
    model = MLPRegressor(hidden_layer_sizes=(32, 16), max_iter=1000, random_state=13, early_stopping=True)
    model.fit(scaler.transform(x[train_idx]), y[train_idx])
    predicted_test = model.predict(scaler.transform(x[test_idx]))

    with args.representatives.open(encoding="utf-8", newline="") as handle:
        candidates = list(csv.DictReader(handle))
    output = []
    for row in candidates:
        vector = features(row["canonical_smiles"])
        if vector is None:
            continue
        prediction = float(model.predict(scaler.transform(np.asarray([vector])))[0])
        output.append({"chembl_id": row["chembl_id"], "canonical_smiles": row["canonical_smiles"],
                       "predicted_logS": f"{prediction:.4f}", "passes_logS_threshold": prediction >= args.threshold,
                       "model_label": "teaching_baseline_esol_mlp"})
    with (args.output_dir / "solubility.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output[0]) if output else ["chembl_id", "canonical_smiles", "predicted_logS", "passes_logS_threshold", "model_label"])
        writer.writeheader(); writer.writerows(output)
    metrics = {"model_label": "teaching_baseline_esol_mlp", "split": "Murcko scaffold GroupShuffleSplit(random_state=13)",
               "n_train": len(train_idx), "n_test": len(test_idx), "test_mae": float(mean_absolute_error(y[test_idx], predicted_test)),
               "test_r2": float(r2_score(y[test_idx], predicted_test)), "screened_candidates": len(candidates),
               "logS_threshold": args.threshold, "passed": sum(row["passes_logS_threshold"] for row in output)}
    (args.output_dir / "solubility_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (args.output_dir / "model.html").write_text(f"<h1>Solubility teaching baseline</h1><pre>{json.dumps(metrics, indent=2)}</pre>", encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
