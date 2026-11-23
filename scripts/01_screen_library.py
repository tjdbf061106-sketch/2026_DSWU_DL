"""Deterministic ChEMBL sampling, Ro5 filtering, and scaffold representatives.

This is a target-independent preparation step. It does not make a biological
claim and does not replace target-specific activity, ADMET, or docking results.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import html
import io
import itertools
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Descriptors, Draw
from rdkit.Chem.Scaffolds import MurckoScaffold


def stable_key(chembl_id: str, namespace: str) -> str:
    return hashlib.sha256(f"{namespace}:{chembl_id}".encode("utf-8")).hexdigest()


def archive_rows(path: Path):
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith((".csv", ".tsv", ".txt"))]
        if not names:
            raise ValueError("No CSV/TSV table was found inside the input ZIP archive.")
        name = names[0]
        with archive.open(name) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8", newline="")
            header = text.readline()
            delimiter = "\t" if header.count("\t") >= header.count(",") else ","
            # chain keeps the 2.9M-row source streaming instead of materialising it.
            reader = csv.DictReader(itertools.chain([header], text), delimiter=delimiter)
            for row_number, row in enumerate(reader, start=2):
                yield row_number, row


def ro5(mol):
    values = {
        "mw": Descriptors.MolWt(mol),
        "logp": Descriptors.MolLogP(mol),
        "hbd": Descriptors.NumHDonors(mol),
        "hba": Descriptors.NumHAcceptors(mol),
    }
    violations = sum((values["mw"] > 500, values["logp"] > 5, values["hbd"] > 5, values["hba"] > 10))
    return values, violations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="ChEMBL ID/SMILES ZIP archive")
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/screening"))
    parser.add_argument("--sample-size", type=int, default=512)
    parser.add_argument("--seed-namespace", default="w13")
    parser.add_argument("--max-ro5-violations", type=int, default=1)
    parser.add_argument("--representatives-per-scaffold", type=int, default=2)
    args = parser.parse_args()
    if args.sample_size < 1 or args.representatives_per_scaffold < 1:
        parser.error("sample-size and representatives-per-scaffold must be positive.")

    source_rows = archive_rows(args.archive)
    total_rows = 0

    def candidates():
        nonlocal total_rows
        for row_number, row in source_rows:
            total_rows += 1
            chembl_id = (row.get("chembl_id") or row.get("CHEMBL_ID") or "").strip()
            smiles = (row.get("smiles") or row.get("SMILES") or "").strip()
            if chembl_id and smiles:
                yield (stable_key(chembl_id, args.seed_namespace), row_number, chembl_id, smiles)

    selected = heapq.nsmallest(args.sample_size, candidates(), key=lambda item: item[0])
    args.output_dir.mkdir(parents=True, exist_ok=True)
    audit, passed = [], []
    canonical_seen = set()
    for _, row_number, chembl_id, smiles in selected:
        record = {"source_row": row_number, "chembl_id": chembl_id, "input_smiles": smiles}
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            record.update(status="rejected", reason="invalid_smiles")
            audit.append(record)
            continue
        canonical = Chem.MolToSmiles(mol, canonical=True)
        record["canonical_smiles"] = canonical
        if canonical in canonical_seen:
            record.update(status="rejected", reason="canonical_duplicate")
            audit.append(record)
            continue
        canonical_seen.add(canonical)
        values, violations = ro5(mol)
        record.update(values, ro5_violations=violations)
        if violations > args.max_ro5_violations:
            record.update(status="rejected", reason="ro5")
            audit.append(record)
            continue
        scaffold = Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(mol), canonical=True)
        record.update(status="ro5_pass", reason="", murcko_scaffold=scaffold)
        audit.append(record)
        passed.append((stable_key(chembl_id, args.seed_namespace), record, mol))

    groups = defaultdict(list)
    for key, record, mol in passed:
        groups[record["murcko_scaffold"]].append((key, record, mol))
    representatives = []
    for scaffold in sorted(groups):
        representatives.extend(sorted(groups[scaffold], key=lambda item: item[0])[: args.representatives_per_scaffold])
    rep_ids = {record["chembl_id"] for _, record, _ in representatives}
    for record in audit:
        if record.get("chembl_id") in rep_ids and record["status"] == "ro5_pass":
            record["status"] = "representative"

    fields = sorted({key for row in audit for key in row})
    with (args.output_dir / "audit.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader(); writer.writerows(audit)
    selected_rows = [record for _, record, _ in representatives]
    with (args.output_dir / "representatives.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader(); writer.writerows(selected_rows)

    counts = {
        "source_rows_seen": total_rows,
        "deterministic_sample_requested": args.sample_size,
        "deterministic_sample_obtained": len(selected),
        "ro5_pass": len(passed),
        "unique_scaffolds": len(groups),
        "representatives": len(representatives),
        "representatives_per_scaffold": args.representatives_per_scaffold,
        "max_ro5_violations": args.max_ro5_violations,
        "status": "success" if len(selected) == args.sample_size else "incomplete_input",
    }
    with (args.output_dir / "counts.json").open("w", encoding="utf-8") as handle:
        json.dump(counts, handle, indent=2)
    if representatives:
        image = Draw.MolsToGridImage([mol for _, _, mol in representatives[:24]],
                                     legends=[row["chembl_id"] for _, row, _ in representatives[:24]],
                                     molsPerRow=4, subImgSize=(240, 180))
        image.save(args.output_dir / "structures.png")
    preview = "\n".join(f"<li>{html.escape(row['chembl_id'])}: {html.escape(row['canonical_smiles'])}</li>" for row in selected_rows[:20])
    (args.output_dir / "check.html").write_text(
        f"<h1>Screening integrity check</h1><pre>{html.escape(json.dumps(counts, indent=2))}</pre><ol>{preview}</ol>",
        encoding="utf-8")
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
