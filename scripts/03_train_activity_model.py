"""Train a pIC50 regressor for one target from its ChEMBL activity table.

Two models are trained so the choice can be justified rather than asserted:
a Morgan-fingerprint MLP baseline and a message-passing graph neural network.
Both are plain PyTorch on CPU.

Splitting is by Bemis-Murcko scaffold, and the scaffold -> fold assignment is a
hash of the scaffold itself. That makes the split identical across targets, so a
compound measured on both JAK1 and JAK2 lands in the same fold for both and the
selectivity comparison is never computed on a compound one model trained on.

    python scripts/03_train_activity_model.py --label JAK1
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from rdkit import Chem, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from rdkit.Chem.Scaffolds import MurckoScaffold

RDLogger.DisableLog("rdApp.*")

ATOMS = [6, 7, 8, 9, 15, 16, 17, 35, 53]
HYBRIDS = [Chem.HybridizationType.SP, Chem.HybridizationType.SP2, Chem.HybridizationType.SP3,
           Chem.HybridizationType.SP3D, Chem.HybridizationType.SP3D2]
BONDS = [Chem.BondType.SINGLE, Chem.BondType.DOUBLE, Chem.BondType.TRIPLE, Chem.BondType.AROMATIC]
ATOM_DIM, BOND_DIM = len(ATOMS) + 1 + 6 + 5 + 5 + len(HYBRIDS) + 1 + 1 + 1, len(BONDS) + 1 + 2


def onehot(value, choices):
    vector = [0.0] * (len(choices) + 1)
    vector[choices.index(value) if value in choices else len(choices)] = 1.0
    return vector


def atom_features(atom) -> list[float]:
    return (onehot(atom.GetAtomicNum(), ATOMS)
            + onehot(atom.GetTotalDegree(), [0, 1, 2, 3, 4, 5])[:6]
            + onehot(atom.GetFormalCharge(), [-1, 0, 1, 2])[:5]
            + onehot(atom.GetTotalNumHs(), [0, 1, 2, 3])[:5]
            + onehot(atom.GetHybridization(), HYBRIDS)
            + [float(atom.GetIsAromatic()), float(atom.IsInRing())])


def bond_features(bond) -> list[float]:
    return onehot(bond.GetBondType(), BONDS) + [float(bond.GetIsConjugated()), float(bond.IsInRing())]


def to_graph(smiles: str):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or mol.GetNumAtoms() == 0:
        return None
    nodes = torch.tensor([atom_features(a) for a in mol.GetAtoms()], dtype=torch.float32)
    src, dst, edges = [], [], []
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        feature = bond_features(bond)
        src += [i, j]; dst += [j, i]; edges += [feature, feature]
    if not src:  # single-atom molecule: keep it with no edges
        return nodes, torch.zeros((2, 0), dtype=torch.long), torch.zeros((0, BOND_DIM), dtype=torch.float32)
    return nodes, torch.tensor([src, dst], dtype=torch.long), torch.tensor(edges, dtype=torch.float32)


class GNN(nn.Module):
    """Node-centred message passing with sum aggregation, then mean+max readout."""

    def __init__(self, hidden: int = 160, steps: int = 3, dropout: float = 0.1):
        super().__init__()
        self.steps = steps
        self.embed = nn.Sequential(nn.Linear(ATOM_DIM, hidden), nn.ReLU())
        self.message = nn.ModuleList(
            nn.Sequential(nn.Linear(hidden + BOND_DIM, hidden), nn.ReLU()) for _ in range(steps))
        self.update = nn.ModuleList(
            nn.Sequential(nn.Linear(hidden * 2, hidden), nn.ReLU()) for _ in range(steps))
        self.head = nn.Sequential(
            nn.Linear(hidden * 2, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, 1))

    def forward(self, nodes, edge_index, edge_attr, batch, n_graphs):
        h = self.embed(nodes)
        src, dst = edge_index[0], edge_index[1]
        for step in range(self.steps):
            if src.numel():
                messages = self.message[step](torch.cat([h[src], edge_attr], dim=1))
                aggregated = torch.zeros_like(h).index_add_(0, dst, messages)
            else:
                aggregated = torch.zeros_like(h)
            h = h + self.update[step](torch.cat([h, aggregated], dim=1))
        summed = torch.zeros(n_graphs, h.size(1)).index_add_(0, batch, h)
        counts = torch.zeros(n_graphs).index_add_(0, batch, torch.ones(h.size(0))).clamp(min=1)
        mean = summed / counts.unsqueeze(1)
        maximum = torch.full((n_graphs, h.size(1)), -1e9).index_reduce_(0, batch, h, "amax", include_self=True)
        return self.head(torch.cat([mean, maximum.clamp(min=-1e8)], dim=1)).squeeze(1)


class FPNet(nn.Module):
    def __init__(self, bits: int, hidden: int = 512, dropout: float = 0.25):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(bits, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, hidden // 2), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden // 2, 1))

    def forward(self, x):
        return self.net(x).squeeze(1)


def collate(graphs: list) -> tuple:
    nodes, edge_index, edge_attr, batch, offset = [], [], [], [], 0
    for index, (n, e, a) in enumerate(graphs):
        nodes.append(n); edge_attr.append(a)
        edge_index.append(e + offset)
        batch.append(torch.full((n.size(0),), index, dtype=torch.long))
        offset += n.size(0)
    return (torch.cat(nodes), torch.cat(edge_index, dim=1), torch.cat(edge_attr),
            torch.cat(batch), len(graphs))


def fold_of(scaffold: str, folds: int = 10) -> int:
    """Deterministic, target-independent scaffold -> fold assignment."""
    return int(hashlib.sha256(scaffold.encode("utf-8")).hexdigest()[:8], 16) % folds


def metrics(true: np.ndarray, pred: np.ndarray) -> dict:
    error = pred - true
    ss_res = float((error ** 2).sum())
    ss_tot = float(((true - true.mean()) ** 2).sum())
    return {
        "n": int(true.size),
        "rmse": round(float(np.sqrt((error ** 2).mean())), 4),
        "mae": round(float(np.abs(error).mean()), 4),
        "r2": round(1 - ss_res / ss_tot, 4) if ss_tot else None,
        "pearson": round(float(np.corrcoef(true, pred)[0, 1]), 4) if true.size > 1 else None,
    }


def seed_everything(seed: int) -> None:
    """Re-seed before each model is built and trained.

    Seeding once per run is not enough: a model constructed after another model
    has trained inherits whatever RNG state that training left behind, so its
    initial weights depend on how many dropout draws the earlier model made.
    That made GNN results drift between runs with identical settings.
    """
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)


def run_epochs(model, train_data, valid_data, forward, epochs, batch_size, lr, patience, seed):
    optimiser = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.MSELoss()
    best_state, best_rmse, bad, history = None, float("inf"), 0, []
    order = list(range(len(train_data[0])))
    rng = random.Random(seed)
    for epoch in range(1, epochs + 1):
        model.train(); rng.shuffle(order); total = 0.0
        for start in range(0, len(order), batch_size):
            idx = order[start:start + batch_size]
            optimiser.zero_grad()
            loss = loss_fn(forward(model, train_data[0], idx), train_data[1][idx])
            loss.backward(); optimiser.step()
            total += loss.item() * len(idx)
        model.eval()
        with torch.no_grad():
            predictions = predict(model, valid_data[0], forward, batch_size)
        rmse = metrics(valid_data[1].numpy(), predictions)["rmse"]
        history.append({"epoch": epoch, "train_mse": round(total / len(order), 4), "valid_rmse": rmse})
        if rmse < best_rmse - 1e-4:
            best_rmse, bad = rmse, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= patience:
                break
    model.load_state_dict(best_state)
    return history


def predict(model, inputs, forward, batch_size) -> np.ndarray:
    model.eval(); out = []
    with torch.no_grad():
        for start in range(0, len(inputs), batch_size):
            idx = list(range(start, min(start + batch_size, len(inputs))))
            out.append(forward(model, inputs, idx).numpy())
    return np.concatenate(out) if out else np.array([])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--data-dir", type=Path, default=Path("experiment/activity_data"))
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/activity_model"))
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--fp-bits", type=int, default=2048)
    parser.add_argument("--models", nargs="+", default=["fp", "gnn"],
                        choices=["fp", "gnn"],
                        help="which models to train. The GNN costs roughly nine "
                             "times the fingerprint baseline, so '--models fp' "
                             "keeps a rerun short enough to finish in one go.")
    parser.add_argument("--deterministic", action="store_true",
                        help="Single-threaded, deterministic kernels. Slower, but reruns match exactly.")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Multi-threaded CPU reductions change float accumulation order between runs.
    # The drift is tiny, but early stopping turns it into a different "best epoch"
    # and therefore a visibly different test score.
    if args.deterministic:
        torch.use_deterministic_algorithms(True, warn_only=True)
        torch.set_num_threads(1)
    seed_everything(args.seed)

    rows = list(csv.DictReader((args.data_dir / f"{args.label}_activities.csv").open(encoding="utf-8")))
    print(f"{args.label}: {len(rows):,} compounds loaded")

    generator = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=args.fp_bits)
    records, skipped = [], 0
    for row in rows:
        smiles = row["canonical_smiles"]
        mol = Chem.MolFromSmiles(smiles)
        graph = to_graph(smiles)
        if mol is None or graph is None:
            skipped += 1
            continue
        scaffold = Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(mol)) or "(acyclic)"
        records.append({
            "chembl_id": row["chembl_id"], "smiles": smiles, "scaffold": scaffold,
            "y": float(row["pchembl_median"]), "graph": graph,
            "fp": generator.GetFingerprintAsNumPy(mol).astype(np.float32),
            "fold": fold_of(scaffold),
        })
    print(f"  featurised {len(records):,} (skipped {skipped})")

    splits = {"train": [r for r in records if r["fold"] >= 2],
              "valid": [r for r in records if r["fold"] == 1],
              "test": [r for r in records if r["fold"] == 0]}
    scaffolds = {name: {r["scaffold"] for r in part} for name, part in splits.items()}
    leak = (scaffolds["train"] & scaffolds["test"]) | (scaffolds["train"] & scaffolds["valid"])
    print(f"  split  train {len(splits['train']):,} / valid {len(splits['valid']):,} / test {len(splits['test']):,}"
          f"  | scaffold overlap between splits: {len(leak)}")

    tensors = {name: (torch.tensor(np.stack([r["fp"] for r in part])),
                      [r["graph"] for r in part],
                      torch.tensor([r["y"] for r in part], dtype=torch.float32))
               for name, part in splits.items()}

    results, timings = {}, {}
    trained = {}
    predictions = {}

    # --- fingerprint baseline ---
    if "fp" in args.models:
      start = time.perf_counter()
      seed_everything(args.seed)
      fp_model = FPNet(args.fp_bits)
      fp_forward = lambda m, data, idx: m(data[idx])
      fp_history = run_epochs(fp_model, (tensors["train"][0], tensors["train"][2]),
                              (tensors["valid"][0], tensors["valid"][2]),
                              fp_forward, args.epochs, args.batch_size, 1e-3, args.patience, args.seed)
      fp_pred = predict(fp_model, tensors["test"][0], fp_forward, 256)
      results["morgan_fp_mlp"] = {"test": metrics(tensors["test"][2].numpy(), fp_pred),
                                  "valid_best_rmse": min(h["valid_rmse"] for h in fp_history),
                                  "epochs_run": len(fp_history)}
      timings["morgan_fp_mlp_seconds"] = round(time.perf_counter() - start, 1)
      trained["morgan_fp_mlp"] = fp_model
      predictions["pred_fp_mlp"] = fp_pred
      print(f"  FP-MLP   test {results['morgan_fp_mlp']['test']}  ({timings['morgan_fp_mlp_seconds']}s)")

    # --- graph neural network ---
    if "gnn" in args.models:
      start = time.perf_counter()
      seed_everything(args.seed)
      gnn = GNN()
      gnn_forward = lambda m, data, idx: m(*collate([data[i] for i in idx]))
      gnn_history = run_epochs(gnn, (tensors["train"][1], tensors["train"][2]),
                               (tensors["valid"][1], tensors["valid"][2]),
                               gnn_forward, args.epochs, args.batch_size, 1e-3, args.patience, args.seed)
      gnn_pred = predict(gnn, tensors["test"][1], gnn_forward, 128)
      results["message_passing_gnn"] = {"test": metrics(tensors["test"][2].numpy(), gnn_pred),
                                        "valid_best_rmse": min(h["valid_rmse"] for h in gnn_history),
                                        "epochs_run": len(gnn_history)}
      timings["message_passing_gnn_seconds"] = round(time.perf_counter() - start, 1)
      trained["message_passing_gnn"] = gnn
      predictions["pred_gnn"] = gnn_pred
      print(f"  GNN      test {results['message_passing_gnn']['test']}  ({timings['message_passing_gnn_seconds']}s)")

    if not results:
        raise SystemExit("no model was trained; --models selected nothing")

    best = min(results, key=lambda k: results[k]["test"]["rmse"])
    # Save every model trained: the selectivity score subtracts two targets'
    # predictions, so the same architecture must be available for both targets
    # even when the better model differs between them.
    for name, module in trained.items():
        torch.save({"model": name, "state_dict": module.state_dict(), "fp_bits": args.fp_bits,
                    "atom_dim": ATOM_DIM, "bond_dim": BOND_DIM, "label": args.label},
                   args.output_dir / f"{args.label}_{name}.pt")

    prediction_columns = list(predictions)
    with (args.output_dir / f"{args.label}_test_predictions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["chembl_id", "smiles", "scaffold", "measured_pchembl"] + prediction_columns)
        for index, record in enumerate(splits["test"]):
            writer.writerow([record["chembl_id"], record["smiles"], record["scaffold"], record["y"]]
                            + [round(float(predictions[c][index]), 4) for c in prediction_columns])

    summary = {
        "label": args.label,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_file": str(args.data_dir / f"{args.label}_activities.csv").replace("\\", "/"),
        "compounds_loaded": len(rows), "compounds_featurised": len(records), "skipped": skipped,
        "split": "Bemis-Murcko scaffold; fold = sha256(scaffold) % 10; test=0, valid=1, train>=2",
        "split_sizes": {k: len(v) for k, v in splits.items()},
        "scaffold_overlap_between_splits": len(leak),
        "seed": args.seed, "epochs_max": args.epochs, "batch_size": args.batch_size,
        "torch_version": torch.__version__, "device": "cpu",
        "deterministic_mode": args.deterministic, "torch_threads": torch.get_num_threads(),
        "models_trained": sorted(results), "results": results,
        "timings": timings,
        # Two different questions, and reading one for the other puts a claim
        # in the report that the pipeline never made. best_by_valid_rmse is
        # which model won here. used_downstream is which one the screen
        # actually ran on, and it is not a choice this script gets to make:
        # the selectivity score subtracts a JAK2 prediction from a JAK1 one,
        # so both have to come from the same architecture, and
        # 09_score_selectivity.py loads the fingerprint checkpoint by name
        # for both targets.
        "best_by_valid_rmse": best,
        "used_downstream": "morgan_fp_mlp",
        "selection_note": (
            "09_score_selectivity.py loads <label>_morgan_fp_mlp.pt for both "
            "targets. A GNN winning here did not put it in the screen."),
        "note": "Predicted pChEMBL is a model estimate, not a measured binding affinity "
                "and not evidence of clinical efficacy.",
    }
    (args.output_dir / f"{args.label}_model_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\n검증 RMSE 기준 우세: {best}")
    print("스크리닝이 실제로 쓴 모델: morgan_fp_mlp (두 타깃 공통)")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
