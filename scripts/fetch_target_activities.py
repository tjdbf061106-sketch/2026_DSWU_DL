"""Download ChEMBL activities for one target and build a modelling dataset.

Keeps only exact nM potency measurements with a pChEMBL value, de-duplicates by
canonical SMILES (median pChEMBL when a compound was measured more than once),
and reports how much usable data a target actually offers. This is the training
set for a target activity model, and the evidence for choosing between targets.

    python scripts/fetch_target_activities.py --target CHEMBL3553 --label TYK2
"""
from __future__ import annotations

import argparse
import csv
import json
import ssl
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")

BASE = "https://www.ebi.ac.uk/chembl/api/data/activity.json"
UA = "virtual-screening-coursework/1.0"
PAGE = 1000

try:
    import certifi

    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()


def get_json(url: str, retries: int = 3):
    for attempt in range(retries):
        request = Request(url, headers={"Accept": "application/json", "User-Agent": UA})
        try:
            with urlopen(request, timeout=120, context=SSL_CONTEXT) as response:
                return json.load(response)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
            if attempt == retries - 1:
                return None
    return None


def download(target: str, kinds: list[str]) -> list[dict]:
    """Page through exact nM measurements that carry a pChEMBL value."""
    records, offset = [], 0
    while True:
        params = {
            "target_chembl_id": target,
            "standard_type__in": ",".join(kinds),
            "standard_relation": "=",
            "standard_units": "nM",
            "pchembl_value__isnull": "false",
            "data_validity_comment__isnull": "true",
            "limit": PAGE,
            "offset": offset,
        }
        data = get_json(f"{BASE}?{urlencode(params)}")
        if not data:
            print(f"  ! request failed at offset {offset}; stopping with {len(records)} records")
            break
        batch = data.get("activities", [])
        records.extend(batch)
        total = data.get("page_meta", {}).get("total_count", 0)
        offset += PAGE
        print(f"  {min(offset, total)}/{total}", end="\r")
        if offset >= total or not batch:
            break
    print()
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="ChEMBL target id, e.g. CHEMBL3553")
    parser.add_argument("--label", required=True, help="Short name used in filenames, e.g. TYK2")
    parser.add_argument("--types", default="IC50,Ki,Kd")
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/activity_data"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    kinds = [t.strip() for t in args.types.split(",") if t.strip()]
    print(f"{args.label} ({args.target}): downloading {'/'.join(kinds)} ...")
    raw = download(args.target, kinds)

    # Group by canonical structure; one compound measured N times stays one row.
    by_smiles: dict[str, list[dict]] = defaultdict(list)
    invalid = 0
    for record in raw:
        smiles = record.get("canonical_smiles")
        pchembl = record.get("pchembl_value")
        if not smiles or pchembl is None:
            continue
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            invalid += 1
            continue
        by_smiles[Chem.MolToSmiles(mol)].append(record)

    rows = []
    for canonical, group in by_smiles.items():
        values = [float(r["pchembl_value"]) for r in group]
        rows.append({
            "chembl_id": group[0].get("molecule_chembl_id", ""),
            "canonical_smiles": canonical,
            "pchembl_median": round(statistics.median(values), 3),
            "pchembl_min": round(min(values), 3),
            "pchembl_max": round(max(values), 3),
            "n_measurements": len(values),
            "spread": round(max(values) - min(values), 3),
            "standard_types": ";".join(sorted({r.get("standard_type", "") for r in group})),
            "n_assays": len({r.get("assay_chembl_id") for r in group}),
        })
    rows.sort(key=lambda r: -r["pchembl_median"])

    out = args.output_dir / f"{args.label}_activities.csv"
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

    medians = [r["pchembl_median"] for r in rows]
    # A compound measured repeatedly with a wide spread is noisy label data.
    repeated = [r for r in rows if r["n_measurements"] > 1]
    summary = {
        "target_chembl_id": args.target,
        "label": args.label,
        "accessed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "filter": f"standard_type in {kinds}; relation '='; units nM; pchembl_value present; no validity comment",
        "raw_records": len(raw),
        "invalid_smiles_dropped": invalid,
        "unique_compounds": len(rows),
        "assays": len({r.get("assay_chembl_id") for r in raw}),
        "standard_type_counts": dict(Counter(r.get("standard_type") for r in raw)),
        "pchembl_median_of_medians": round(statistics.median(medians), 3),
        "pchembl_min": round(min(medians), 3),
        "pchembl_max": round(max(medians), 3),
        "pchembl_stdev": round(statistics.stdev(medians), 3) if len(medians) > 1 else None,
        "compounds_with_repeat_measurements": len(repeated),
        "median_spread_of_repeats": round(statistics.median([r["spread"] for r in repeated]), 3) if repeated else None,
        "compounds_above_pchembl_7": sum(1 for v in medians if v >= 7.0),
        "output_file": str(out).replace("\\", "/"),
    }
    (args.output_dir / f"{args.label}_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
