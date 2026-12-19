"""Check REINVENT-generated molecules and hand the survivors to the same filters.

A generative model is only an extension of the search if its output is judged by
the criteria the rest of the project already uses.  So this script does the part
that is specific to generated structures -- are the SMILES even valid, are they
distinct from one another, and are they new to the library we screened -- and
then writes a candidate file in the layout `09_score_selectivity.py` and
`11_applicability_domain.py` already read.  Nothing is re-implemented here that
those scripts do, because a second copy of a filter is a filter that can drift.

    python -I scripts/25_evaluate_generated.py \\
        --generated experiment/reinvent/generated_raw.csv \\
        --library data/screening_full/representatives.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors
from rdkit.Chem.Scaffolds import MurckoScaffold

REPO = Path(__file__).resolve().parent.parent
RDLogger.DisableLog("rdApp.*")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def ro5_violations(mol) -> tuple[int, dict]:
    """The same four Lipinski tests `07_screen_full_library.py` applies."""
    mw = Descriptors.MolWt(mol)
    logp = Descriptors.MolLogP(mol)
    hbd = Descriptors.NumHDonors(mol)
    hba = Descriptors.NumHAcceptors(mol)
    violations = sum((mw > 500, logp > 5, hbd > 5, hba > 10))
    return violations, {"mw": round(mw, 2), "logp": round(logp, 3),
                        "hbd": hbd, "hba": hba}


def generic_scaffold(mol) -> str:
    """Ring framework with atom types and bond orders erased."""
    try:
        return Chem.MolToSmiles(
            MurckoScaffold.MakeScaffoldGeneric(MurckoScaffold.GetScaffoldForMol(mol)))
    except Exception:
        return ""


def library_smiles(path: Path, column: str, report_every: int) -> set[str]:
    """Stream the screened library and keep only its canonical SMILES."""
    seen: set[str] = set()
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if column not in (reader.fieldnames or []):
            raise SystemExit(f"'{column}' 열이 없습니다: {path}")
        for n, row in enumerate(reader, 1):
            seen.add(row[column])
            if n % report_every == 0:
                print(f"    라이브러리 {n:,}행 읽음", flush=True)
    return seen


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated", required=True, type=Path,
                        help="REINVENT sampling output (SMILES column)")
    parser.add_argument("--library", type=Path,
                        default=Path("data/screening_full/representatives.csv"),
                        help="the screened library, for the novelty check")
    parser.add_argument("--library-column", default="canonical_smiles")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("experiment/reinvent"))
    parser.add_argument("--max-ro5-violations", type=int, default=1)
    parser.add_argument("--prefix", default="GEN")
    parser.add_argument("--report-every", type=int, default=250000)
    args = parser.parse_args()

    source = REPO / args.generated if not args.generated.is_absolute() else args.generated
    out_dir = REPO / args.output_dir if not args.output_dir.is_absolute() else args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if not source.exists():
        print(f"입력이 없습니다: {source}")
        return 1

    started = time.time()
    rows = list(csv.DictReader(source.open(encoding="utf-8", newline="")))
    if not rows:
        print("생성 결과가 비어 있습니다.")
        return 1
    smiles_col = "SMILES" if "SMILES" in rows[0] else list(rows[0])[0]
    print(f"생성 분자 {len(rows):,}개를 읽었습니다  ({smiles_col} 열)")

    counts = {"read": len(rows), "invalid": 0, "duplicate": 0,
              "ro5_rejected": 0, "pass": 0}
    kept: list[dict] = []
    seen_canonical: set[str] = set()
    scaffolds: set[str] = set()

    for row in rows:
        mol = Chem.MolFromSmiles(row[smiles_col])
        if mol is None:
            counts["invalid"] += 1
            continue
        canonical = Chem.MolToSmiles(mol)
        if canonical in seen_canonical:
            counts["duplicate"] += 1
            continue
        seen_canonical.add(canonical)
        violations, props = ro5_violations(mol)
        if violations > args.max_ro5_violations:
            counts["ro5_rejected"] += 1
            continue
        counts["pass"] += 1
        framework = generic_scaffold(mol)
        if framework:
            scaffolds.add(framework)
        kept.append({"chembl_id": f"{args.prefix}{counts['pass']:05d}",
                     "canonical_smiles": canonical,
                     "ro5_violations": violations, **props,
                     "generic_scaffold": framework})

    print(f"  무효 {counts['invalid']:,} · 중복 {counts['duplicate']:,} · "
          f"Ro5 탈락 {counts['ro5_rejected']:,} · 통과 {counts['pass']:,}")

    novelty = {"checked": False}
    lib_path = REPO / args.library if not args.library.is_absolute() else args.library
    if lib_path.exists():
        print(f"  스크리닝한 라이브러리와 대조합니다: {lib_path.name}")
        known = library_smiles(lib_path, args.library_column, args.report_every)
        already = sum(1 for row in kept if row["canonical_smiles"] in known)
        for row in kept:
            row["in_screened_library"] = row["canonical_smiles"] in known
        novelty = {"checked": True, "library_size": len(known),
                   "already_in_library": already,
                   "new_to_library": counts["pass"] - already,
                   "new_percent": round(
                       (counts["pass"] - already) / counts["pass"] * 100, 2)
                   if counts["pass"] else 0.0}
        print(f"    라이브러리 {len(known):,}개 중 겹치는 것 {already}개, "
              f"새 구조 {novelty['new_to_library']:,}개 "
              f"({novelty['new_percent']}%)")
    else:
        print(f"  라이브러리가 없어 신규성 검사를 건너뜁니다: {lib_path}")
        for row in kept:
            row["in_screened_library"] = ""

    candidates = out_dir / "generated_candidates.csv"
    fields = ["chembl_id", "canonical_smiles", "mw", "logp", "hbd", "hba",
              "ro5_violations", "generic_scaffold", "in_screened_library"]
    with candidates.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in kept:
            writer.writerow({k: row.get(k, "") for k in fields})

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": str(args.generated).replace("\\", "/"),
        "counts": counts,
        "validity_percent": round((counts["read"] - counts["invalid"])
                                  / counts["read"] * 100, 2),
        "unique_percent": round(counts["pass"] + counts["ro5_rejected"]
                                and (counts["read"] - counts["invalid"] - counts["duplicate"])
                                / counts["read"] * 100, 2),
        "ro5_pass_percent": round(counts["pass"] /
                                  max(counts["read"] - counts["invalid"] - counts["duplicate"], 1)
                                  * 100, 2),
        "distinct_generic_scaffolds": len(scaffolds),
        "novelty": novelty,
        "max_ro5_violations": args.max_ro5_violations,
        "seconds": round(time.time() - started, 1),
    }
    (out_dir / "generation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\n  {candidates.relative_to(REPO)}  ({counts['pass']:,}개)")
    print(f"  뼈대 {len(scaffolds):,}종 · {summary['seconds']}초")
    print("\n다음: 같은 기준으로 재평가합니다")
    print("  python -I scripts/09_score_selectivity.py "
          "--candidates experiment/reinvent/generated_candidates.csv "
          "--output-dir experiment/reinvent --top 2000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
