"""Score screened compounds for JAK1 potency and for selectivity over JAK2.

A compound that inhibits JAK1 hard but JAK2 just as hard is not the compound we
want: JAK2 inhibition is what drives the anaemia and thrombocytopenia that
limit this drug class.  The score that matters is therefore the difference,
predicted JAK1 pChEMBL minus predicted JAK2 pChEMBL, and the two predictions
must come from models of the same architecture trained the same way -- or the
difference records a difference between the models instead of between targets.

Nothing is held for the whole library.  Candidates stream through in chunks,
and only the shortlist, a histogram and running totals survive each chunk, so
memory follows the shortlist size rather than the number of compounds scored.

    python -I scripts/09_score_selectivity.py \\
        --candidates data/screening_full/representatives.csv \\
        --top 2000
"""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from rdkit import Chem, RDLogger
from rdkit.Chem import rdFingerprintGenerator

import importlib.util

REPO = Path(__file__).resolve().parent.parent
RDLogger.DisableLog("rdApp.*")

def shown(path: Path) -> str:
    """Repo-relative when it is in the repo; an output dir may be anywhere."""
    try:
        return str(path.relative_to(REPO)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def load_training_module():
    """Reuse the network definition from training rather than restating it.

    A second copy of the architecture is a copy that can drift from the one
    whose weights are being loaded, and the mismatch would surface as a silent
    shape error or, worse, as wrong numbers.
    """
    path = REPO / "scripts" / "03_train_activity_model.py"
    spec = importlib.util.spec_from_file_location("train_activity", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_model(label: str, model_dir: Path, training):
    checkpoint_path = model_dir / f"{label}_morgan_fp_mlp.pt"
    if not checkpoint_path.exists():
        raise SystemExit(f"missing checkpoint: {checkpoint_path}\n"
                         f"  train it first: python -I scripts/03_train_activity_model.py "
                         f"--label {label} --deterministic --models fp")
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    model = training.FPNet(checkpoint["fp_bits"])
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    return model, checkpoint


def read_summary(label: str, model_dir: Path) -> dict:
    path = model_dir / f"{label}_model_summary.json"
    if not path.exists():
        return {}
    summary = json.loads(path.read_text(encoding="utf-8"))
    return {
        "test": summary["results"]["morgan_fp_mlp"]["test"],
        "deterministic_mode": summary.get("deterministic_mode"),
        "trained_at_utc": summary.get("trained_at_utc"),
        "split_sizes": summary.get("split_sizes"),
    }


def chunks(reader, size: int):
    batch = []
    for row in reader:
        batch.append(row)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", default="data/screening_full/representatives.csv")
    parser.add_argument("--model-dir", type=Path, default=Path("experiment/activity_model"))
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/screening_full"))
    parser.add_argument("--smiles-column", default="canonical_smiles")
    parser.add_argument("--id-column", default="chembl_id")
    parser.add_argument("--primary", default="JAK1")
    parser.add_argument("--anti-target", default="JAK2")
    parser.add_argument("--top", type=int, default=2000,
                        help="how many compounds the shortlist keeps")
    parser.add_argument("--min-primary", type=float, default=7.0,
                        help="a compound must clear this predicted pChEMBL on the "
                             "primary target before its selectivity counts")
    parser.add_argument("--chunk-size", type=int, default=4096)
    parser.add_argument("--fp-bits", type=int, default=2048)
    parser.add_argument("--progress-every", type=int, default=50000)
    args = parser.parse_args()

    training = load_training_module()
    primary_model, primary_ckpt = load_model(args.primary, REPO / args.model_dir, training)
    anti_model, anti_ckpt = load_model(args.anti_target, REPO / args.model_dir, training)
    if primary_ckpt["fp_bits"] != anti_ckpt["fp_bits"]:
        raise SystemExit("the two models were trained on different fingerprint sizes")

    bits = primary_ckpt["fp_bits"]
    generator = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=bits)

    candidates_path = (REPO / args.candidates).resolve()
    out_dir = (REPO / args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Bounded state only: a heap of the best `--top`, a histogram, and counters.
    shortlist: list[tuple[float, int, dict]] = []
    tie_breaker = 0
    edges = np.arange(-4.0, 4.0001, 0.1)
    histogram = np.zeros(len(edges) - 1, dtype=np.int64)
    # The primary-target distribution answers a question the shortlist cannot:
    # whether the model tells random library compounds apart from the actives it
    # was trained on, or just returns something near the training mean for
    # everything it has not seen.
    primary_edges = np.arange(3.0, 12.0001, 0.1)
    primary_histogram = np.zeros(len(primary_edges) - 1, dtype=np.int64)
    # Selectivity among compounds that cleared the potency floor, kept apart
    # from selectivity across everything. A compound can look selective merely
    # by being weak on both targets, and only this histogram excludes those --
    # so only this one can be marked with the shortlist cut.
    eligible_histogram = np.zeros(len(edges) - 1, dtype=np.int64)
    scored = invalid = below_floor = 0
    primary_sum = selectivity_sum = 0.0

    started = time.perf_counter()
    print(f"후보      {candidates_path.name}")
    print(f"모델      {args.primary} / {args.anti_target}  (Morgan {bits}비트 + MLP)")

    with candidates_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for batch in chunks(reader, args.chunk_size):
            rows, features = [], []
            for row in batch:
                mol = Chem.MolFromSmiles(row[args.smiles_column])
                if mol is None:
                    invalid += 1
                    continue
                rows.append(row)
                features.append(generator.GetFingerprintAsNumPy(mol))
            if not rows:
                continue

            tensor = torch.from_numpy(np.asarray(features, dtype=np.float32))
            with torch.no_grad():
                primary_pred = primary_model(tensor).numpy()
                anti_pred = anti_model(tensor).numpy()
            selectivity = primary_pred - anti_pred

            histogram += np.histogram(selectivity, bins=edges)[0]
            primary_histogram += np.histogram(primary_pred, bins=primary_edges)[0]
            eligible_mask = primary_pred >= args.min_primary
            if eligible_mask.any():
                eligible_histogram += np.histogram(
                    selectivity[eligible_mask], bins=edges)[0]
            scored += len(rows)
            primary_sum += float(primary_pred.sum())
            selectivity_sum += float(selectivity.sum())

            for row, p, a, s in zip(rows, primary_pred, anti_pred, selectivity):
                if p < args.min_primary:
                    below_floor += 1
                    continue
                record = {
                    args.id_column: row[args.id_column],
                    "canonical_smiles": row[args.smiles_column],
                    "murcko_scaffold": row.get("murcko_scaffold", ""),
                    f"pred_{args.primary}": round(float(p), 4),
                    f"pred_{args.anti_target}": round(float(a), 4),
                    "selectivity": round(float(s), 4),
                    "mw": row.get("mw", ""), "logp": row.get("logp", ""),
                }
                tie_breaker += 1
                # heapq keeps the smallest; pushing then popping the worst
                # leaves the best `--top` behind without sorting everything.
                if len(shortlist) < args.top:
                    heapq.heappush(shortlist, (float(s), tie_breaker, record))
                elif s > shortlist[0][0]:
                    heapq.heapreplace(shortlist, (float(s), tie_breaker, record))

            if scored % args.progress_every < args.chunk_size:
                rate = scored / (time.perf_counter() - started)
                print(f"  진행  {scored:,}개  ({rate:,.0f}개/초)", flush=True)

    elapsed = time.perf_counter() - started
    ranked = sorted(shortlist, key=lambda item: item[0], reverse=True)

    shortlist_path = out_dir / "selectivity_shortlist.csv"
    if ranked:
        columns = list(ranked[0][2])
        with shortlist_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["rank"] + columns)
            writer.writeheader()
            for rank, (_, _, record) in enumerate(ranked, start=1):
                writer.writerow({"rank": rank, **record})

    summary = {
        "scored_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "candidates_file": str(args.candidates).replace("\\", "/"),
        "models": {
            args.primary: read_summary(args.primary, REPO / args.model_dir),
            args.anti_target: read_summary(args.anti_target, REPO / args.model_dir),
            "architecture": "morgan_fp_mlp (same for both, as the subtraction requires)",
            "fingerprint_bits": bits,
        },
        "rules": {
            "selectivity": f"predicted {args.primary} pChEMBL - predicted {args.anti_target} pChEMBL",
            "primary_floor": args.min_primary,
            "shortlist_size": args.top,
        },
        "counts": {
            "scored": scored,
            "invalid_smiles": invalid,
            "below_primary_floor": below_floor,
            "eligible": scored - below_floor,
            "shortlist": len(ranked),
        },
        "means": {
            f"predicted_{args.primary}": round(primary_sum / scored, 4) if scored else None,
            "selectivity": round(selectivity_sum / scored, 4) if scored else None,
        },
        "shortlist_range": {
            "best_selectivity": ranked[0][0] if ranked else None,
            "worst_in_shortlist": ranked[-1][0] if ranked else None,
        },
        "selectivity_histogram": {
            "bin_edges": [round(float(e), 2) for e in edges],
            "counts": histogram.tolist(),
            "counts_eligible": eligible_histogram.tolist(),
            "eligible_means": f"predicted {args.primary} >= {args.min_primary}",
        },
        f"predicted_{args.primary}_histogram": {
            "bin_edges": [round(float(e), 2) for e in primary_edges],
            "counts": primary_histogram.tolist(),
        },
        "timing_seconds": round(elapsed, 1),
        "molecules_per_second": round(scored / elapsed, 1) if elapsed else None,
        "note": ("Predicted values are model estimates, not measured affinity. "
                 "A high selectivity score is a reason to dock a compound, not "
                 "evidence that it is selective."),
    }
    summary_path = out_dir / "selectivity_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")

    print(f"채점      {scored:,}개  ({elapsed:.0f}초, 초당 {scored / elapsed:,.0f}개)")
    print(f"무효      {invalid:,}개")
    print(f"{args.primary} {args.min_primary} 미만  {below_floor:,}개 제외")
    if ranked:
        print(f"최종 후보 {len(ranked):,}개"
              f"  선택성 {ranked[-1][0]:.3f} ~ {ranked[0][0]:.3f}")
        print(f"          {shown(shortlist_path)}")
    print(f"기록      {shown(summary_path)}")


if __name__ == "__main__":
    main()
