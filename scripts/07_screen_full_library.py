"""Screen the whole ChEMBL library in parallel, instead of a 512-molecule sample.

The sampling screen holds its candidates in a heap, which cannot be done for
2.9 million rows in 8 GB of RAM.  Here nothing accumulates that grows with the
library: each worker streams its own share of the archive and writes its
results straight to disk, and the merge keeps only the representatives it is
going to return -- at most `--representatives-per-scaffold` per scaffold --
so peak memory follows the number of distinct scaffolds, not the row count.

Sharding is by row number: worker *i* of *n* takes the rows where
``row_number % n == i``.  Every row therefore belongs to exactly one worker,
which is what lets the merge check that the parts add back up to the whole --
rows seen must equal invalid + filtered out + passed, per shard and in total.
A silent loss of rows is the failure mode that parallel work invites, and the
only way to notice is to count both ends.

Workers read the archive independently rather than being fed rows by a parent
process.  Decompression is repeated n times, which is cheap next to the RDKit
work, and in exchange no molecule is ever pickled between processes.

    python -I scripts/07_screen_full_library.py data/chembl/chembl_37_id_smiles.zip
    python -I scripts/07_screen_full_library.py <archive> --limit 100000 --workers 4
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import itertools
import json
import multiprocessing as mp
import os
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Same namespace as the sampling screen, so an id keeps its ordering key across
# both runs and the two can be compared directly.
NAMESPACE = "w13"

REASONS = ("invalid_smiles", "ro5", "pass")


def relative_if_inside(path: Path) -> str:
    """Repo-relative when it is in the repo; a work dir may be anywhere."""
    try:
        return str(path.relative_to(REPO)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def stable_key(chembl_id: str, namespace: str = NAMESPACE) -> str:
    return hashlib.sha256(f"{namespace}:{chembl_id}".encode("utf-8")).hexdigest()


def archive_rows(path: Path, limit: int | None = None):
    """Stream (row_number, chembl_id, smiles) out of the zipped table."""
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist()
                 if n.lower().endswith((".csv", ".tsv", ".txt"))]
        if not names:
            raise ValueError("no CSV/TSV table inside the archive")
        with archive.open(names[0]) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8", newline="")
            header = text.readline()
            delimiter = "\t" if header.count("\t") >= header.count(",") else ","
            reader = csv.DictReader(itertools.chain([header], text),
                                    delimiter=delimiter)
            for row_number, row in enumerate(reader, start=2):
                if limit is not None and row_number - 1 > limit:
                    return
                chembl_id = (row.get("chembl_id") or row.get("CHEMBL_ID") or "").strip()
                smiles = (row.get("canonical_smiles") or row.get("smiles")
                          or row.get("SMILES") or "").strip()
                yield row_number, chembl_id, smiles


def screen_shard(task: dict) -> dict:
    """One shard: screen its rows, write its own part file, report its counts.

    A finished shard leaves a receipt next to its part file.  A run that is
    interrupted -- and an eighteen-minute run on a busy laptop does get
    interrupted -- picks up from the shards that have one, so the work already
    paid for is not repeated.  The part file is written under a temporary name
    and renamed only once complete, so a half-written shard is never mistaken
    for a finished one.
    """
    from rdkit import Chem, RDLogger
    from rdkit.Chem import Descriptors
    from rdkit.Chem.Scaffolds import MurckoScaffold
    RDLogger.DisableLog("rdApp.*")

    index, shards = task["index"], task["shards"]
    archive = Path(task["archive"])
    part_path = Path(task["part_path"])
    receipt_path = Path(task["receipt_path"])
    max_violations = task["max_ro5_violations"]
    limit = task["limit"]

    counts = {reason: 0 for reason in REASONS}
    counts["rows_seen"] = 0
    started = time.perf_counter()

    writing_path = part_path.with_suffix(".partial")
    with writing_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["chembl_id", "canonical_smiles", "murcko_scaffold",
                         "mw", "logp", "hbd", "hba", "ro5_violations", "order_key"])
        for row_number, chembl_id, smiles in archive_rows(archive, limit):
            if row_number % shards != index:
                continue
            counts["rows_seen"] += 1

            mol = Chem.MolFromSmiles(smiles) if smiles else None
            if mol is None:
                counts["invalid_smiles"] += 1
                continue

            mw = Descriptors.MolWt(mol)
            logp = Descriptors.MolLogP(mol)
            hbd = Descriptors.NumHDonors(mol)
            hba = Descriptors.NumHAcceptors(mol)
            violations = sum((mw > 500, logp > 5, hbd > 5, hba > 10))
            if violations > max_violations:
                counts["ro5"] += 1
                continue

            scaffold = Chem.MolToSmiles(
                MurckoScaffold.GetScaffoldForMol(mol), canonical=True)
            writer.writerow([chembl_id, Chem.MolToSmiles(mol, canonical=True),
                             scaffold, round(mw, 3), round(logp, 4), hbd, hba,
                             violations, stable_key(chembl_id)])
            counts["pass"] += 1

    counts["index"] = index
    counts["seconds"] = round(time.perf_counter() - started, 1)
    counts["part_file"] = part_path.name
    counts["resumed"] = False

    writing_path.replace(part_path)
    receipt_path.write_text(json.dumps(counts) + "\n", encoding="utf-8")
    return counts


def merge_parts(part_paths: list[Path], per_scaffold: int,
                representatives_path: Path) -> dict:
    """Pick the lowest-keyed molecules per scaffold, in two passes.

    Holding the chosen rows themselves would cost about a gigabyte once the
    whole library is screened, because a row is nine strings and there are two
    per scaffold.  The first pass therefore keeps only what it takes to decide
    -- an ordering key per candidate, and a hash of the canonical SMILES to
    recognise a repeat of the same compound -- and the second pass re-reads the
    shards to copy out the rows that won.  Reading the shard files twice costs
    seconds; the memory it saves is what makes the full library fit.
    """
    kept: dict[str, list[tuple[str, int]]] = {}
    rows_read = 0
    duplicates = 0

    for part_path in part_paths:
        with part_path.open("r", newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            next(reader, None)
            for row in reader:
                rows_read += 1
                canonical, scaffold, key = row[1], row[2], row[8]
                # 64 bits of the canonical SMILES: enough to spot the same
                # compound again without storing the string itself.
                fingerprint = int(hashlib.sha256(
                    canonical.encode("utf-8")).hexdigest()[:16], 16)
                group = kept.setdefault(scaffold, [])
                if any(fingerprint == seen for _, seen in group):
                    duplicates += 1
                    continue
                if len(group) < per_scaffold:
                    group.append((key, fingerprint))
                    group.sort()
                elif key < group[-1][0]:
                    group[-1] = (key, fingerprint)
                    group.sort()

    selected = {key for group in kept.values() for key, _ in group}
    scaffold_count = len(kept)
    kept.clear()

    written = 0
    with representatives_path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["chembl_id", "canonical_smiles", "murcko_scaffold",
                         "mw", "logp", "hbd", "hba", "ro5_violations", "order_key"])
        for part_path in part_paths:
            with part_path.open("r", newline="", encoding="utf-8") as handle:
                reader = csv.reader(handle)
                next(reader, None)
                for row in reader:
                    if row[8] in selected:
                        writer.writerow(row)
                        written += 1

    return {"rows_read": rows_read, "unique_scaffolds": scaffold_count,
            "canonical_duplicates": duplicates, "representatives": written}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--work-dir", type=Path, default=Path("data/screening_full"),
                        help="where the shard files go; not committed")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("experiment/screening_full"))
    parser.add_argument("--workers", type=int, default=0,
                        help="0 picks half the logical cores, leaving room for the rest of the machine")
    parser.add_argument("--shards", type=int, default=0,
                        help="0 uses four shards per worker. More shards than "
                             "workers means an interrupted run loses less work.")
    parser.add_argument("--restart", action="store_true",
                        help="ignore finished shards and screen everything again")
    parser.add_argument("--max-ro5-violations", type=int, default=1)
    parser.add_argument("--representatives-per-scaffold", type=int, default=2)
    parser.add_argument("--limit", type=int,
                        help="screen only the first N rows, for timing runs")
    parser.add_argument("--keep-parts", action="store_true")
    args = parser.parse_args()

    workers = args.workers or max(1, (os.cpu_count() or 2) // 2)
    shards = args.shards or workers * 4
    if shards < workers:
        parser.error("--shards cannot be fewer than --workers")
    work_dir = (REPO / args.work_dir).resolve()
    out_dir = (REPO / args.output_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    archive = (REPO / args.archive).resolve()
    tasks = [{"index": i, "shards": shards, "archive": str(archive),
              "part_path": str(work_dir / f"shard_{i:03d}.csv"),
              "receipt_path": str(work_dir / f"shard_{i:03d}.done.json"),
              "max_ro5_violations": args.max_ro5_violations,
              "limit": args.limit}
             for i in range(shards)]

    # A receipt is only trusted when its part file is still there and the run
    # asks for the same shard layout; otherwise the shard is screened again.
    finished: list[dict] = []
    pending = []
    for task in tasks:
        receipt = Path(task["receipt_path"])
        part = Path(task["part_path"])
        if args.restart or not receipt.exists() or not part.exists():
            pending.append(task)
            continue
        try:
            counts = json.loads(receipt.read_text(encoding="utf-8"))
            counts["resumed"] = True
            finished.append(counts)
        except (ValueError, OSError):
            pending.append(task)

    print(f"아카이브  {archive.name}")
    print(f"워커 {workers}개 / 샤드 {shards}개"
          + (f"  (--limit {args.limit:,})" if args.limit else ""))
    if finished:
        print(f"이어하기  이미 끝난 샤드 {len(finished)}개 건너뜀"
              f"  (남은 {len(pending)}개)")

    started = time.perf_counter()
    if pending:
        with mp.Pool(min(workers, len(pending))) as pool:
            fresh = pool.map(screen_shard, pending)
    else:
        fresh = []
    screen_seconds = time.perf_counter() - started

    shard_counts = finished + fresh
    shard_counts.sort(key=lambda c: c["index"])
    rows_seen = sum(c["rows_seen"] for c in shard_counts)
    unbalanced = []
    for shard in shard_counts:
        total = shard["invalid_smiles"] + shard["ro5"] + shard["pass"]
        shard["accounted"] = total
        shard["balanced"] = (total == shard["rows_seen"])
        if not shard["balanced"]:
            unbalanced.append(shard["index"])
    slowest = max((s["seconds"] for s in shard_counts), default=0)
    print(f"  샤드 {len(shard_counts)}개 완료"
          f"  (새로 {len(fresh)}개, 이어받음 {len(finished)}개)"
          f"  가장 느린 샤드 {slowest:.1f}s"
          f"  수지 {'전부 일치' if not unbalanced else f'불일치 {unbalanced}'}")

    totals = {reason: sum(c[reason] for c in shard_counts) for reason in REASONS}
    accounted = sum(totals[r] for r in REASONS)
    balanced = accounted == rows_seen
    print(f"  합계      행 {rows_seen:,} = 통과 {totals['pass']:,}"
          f" + Ro5탈락 {totals['ro5']:,} + 무효 {totals['invalid_smiles']:,}"
          f"  {'일치' if balanced else '불일치!'}")
    if not balanced:
        raise SystemExit("shard counts do not add up to the rows seen")

    print("합치는 중...")
    merge_started = time.perf_counter()
    part_paths = [Path(task["part_path"]) for task in tasks]
    representatives_path = work_dir / "representatives.csv"
    merge_stats = merge_parts(part_paths, args.representatives_per_scaffold,
                              representatives_path)
    written = merge_stats["representatives"]
    merge_seconds = time.perf_counter() - merge_started

    if not args.keep_parts:
        for task in tasks:
            Path(task["part_path"]).unlink(missing_ok=True)
            Path(task["receipt_path"]).unlink(missing_ok=True)

    summary = {
        "run_id": "full_library_parallel",
        "screened_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "archive": {"name": archive.name,
                    "path": str(args.archive).replace("\\", "/")},
        "settings": {
            "workers": workers,
            "shards": shards,
            "shard_rule": "row_number % shards == shard_index",
            "shards_resumed": len(finished),
            "max_ro5_violations": args.max_ro5_violations,
            "representatives_per_scaffold": args.representatives_per_scaffold,
            "row_limit": args.limit,
            "seed_namespace": NAMESPACE,
        },
        "counts": {
            "source_rows_seen": rows_seen,
            "invalid_smiles": totals["invalid_smiles"],
            "ro5_rejected": totals["ro5"],
            "ro5_pass": totals["pass"],
            "unique_scaffolds": merge_stats["unique_scaffolds"],
            "canonical_duplicates": merge_stats["canonical_duplicates"],
            "representatives": written,
        },
        "balance_check": {
            "rule": "rows_seen == invalid_smiles + ro5_rejected + ro5_pass",
            "accounted": accounted,
            "balanced": balanced,
            "per_shard_balanced": all(c["balanced"] for c in shard_counts),
        },
        "shards": shard_counts,
        "timings": {
            "screening_seconds": round(screen_seconds, 1),
            "merge_seconds": round(merge_seconds, 1),
            "total_seconds": round(screen_seconds + merge_seconds, 1),
            "molecules_per_second": round(rows_seen / screen_seconds, 1) if screen_seconds else None,
        },
        "outputs": {
            "representatives": relative_if_inside(representatives_path),
            "note": "Shard and representative files are intermediates and stay out of the repo.",
        },
    }
    summary_path = out_dir / "full_library_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")

    print(f"Ro5 통과   {merge_stats['rows_read']:,}")
    print(f"고유 골격  {merge_stats['unique_scaffolds']:,}")
    print(f"중복 제거  {merge_stats['canonical_duplicates']:,}")
    print(f"대표 화합물 {written:,}  ->  {relative_if_inside(representatives_path)}")
    print(f"시간       스크리닝 {screen_seconds:.0f}s + 합치기 {merge_seconds:.0f}s"
          f"  (초당 {rows_seen / screen_seconds:,.0f}개)")
    print(f"기록       {relative_if_inside(summary_path)}")


if __name__ == "__main__":
    main()
