"""Turn screened SMILES into 3D structures GNINA can dock.

A SMILES string carries no coordinates, and GNINA docks atoms in space, so
every candidate needs one embedded conformer first.  GNINA searches ligand
torsions itself, so a single reasonable starting conformer per molecule is
enough -- generating many here would multiply the docking cost without adding
anything the search does not already cover.

Everything is seeded: ETKDG picks starting coordinates at random, so without a
fixed seed the same molecule gets different input geometry on every run, and
the docking scores drift for a reason that has nothing to do with the
molecules.

Typical use -- the candidates that passed the solubility filter, and a
regenerated copy of the crystal ligand for the redocking check::

    python -I scripts/05_prepare_ligands.py \
        --input experiment/screening/solubility.csv \
        --filter-column passes_logS_threshold --filter-value True \
        --output experiment/docking/ligands_logS_pass.sdf

    python -I scripts/05_prepare_ligands.py \
        --smiles "COc1ccc(Cl)cc1-c1nn(C)cc1NC(=O)c1cncc2cn(C)nc12" --name KEV \
        --output experiment/docking/KEV_regenerated.sdf
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_rows(path: Path, id_column: str, smiles_column: str,
              filter_column: str | None, filter_value: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = {id_column, smiles_column} - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"{path} has no column(s): {sorted(missing)}")
        if filter_column and filter_column not in (reader.fieldnames or []):
            raise SystemExit(f"{path} has no column: {filter_column}")
        for row in reader:
            if filter_column and row[filter_column] != filter_value:
                continue
            rows.append((row[id_column], row[smiles_column]))
    return rows


def embed(smiles: str, name: str, seed: int, max_attempts: int,
          max_iterations: int, time_budget: float):
    """SMILES -> one optimised 3D conformer, or a reason it could not be made.

    Both limits exist because some molecules cannot be embedded at all, and
    distance geometry is slow to say so.  A bridged polycyclic cage with many
    stereocentres can take over ten seconds to report one failure; retried
    without limits, a single such molecule outlasts the whole rest of the set.
    `max_iterations` bounds one attempt, `time_budget` bounds the retries.
    """
    from rdkit import Chem
    from rdkit.Chem import AllChem

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None, "invalid_smiles"

    # Hydrogens must be explicit before embedding: geometry around sp3 centres
    # and the force-field minimisation both depend on them.
    mol = Chem.AddHs(mol)

    params = AllChem.ETKDGv3()
    params.randomSeed = seed
    params.useSmallRingTorsions = True
    params.maxIterations = max_iterations

    deadline = time.perf_counter() + time_budget
    embedded = AllChem.EmbedMolecule(mol, params) == 0
    if not embedded:
        # Distance geometry can fail on strained or heavily bridged systems;
        # retry from random starting coordinates before giving up.
        params.useRandomCoords = True
        for attempt in range(1, max_attempts + 1):
            if time.perf_counter() >= deadline:
                return None, "embedding_timed_out"
            params.randomSeed = seed + attempt
            if AllChem.EmbedMolecule(mol, params) == 0:
                embedded = True
                break
        if not embedded:
            return None, "embedding_failed"

    # MMFF94 covers most drug-like chemistry; UFF is the fallback for the rest.
    force_field = "none"
    if AllChem.MMFFHasAllMoleculeParams(mol):
        if AllChem.MMFFOptimizeMolecule(mol, maxIters=2000) == 0:
            force_field = "MMFF94"
        else:
            force_field = "MMFF94_not_converged"
    elif AllChem.UFFHasAllMoleculeParams(mol):
        if AllChem.UFFOptimizeMolecule(mol, maxIters=2000) == 0:
            force_field = "UFF"
        else:
            force_field = "UFF_not_converged"

    mol.SetProp("_Name", name)
    mol.SetProp("source_smiles", smiles)
    mol.SetProp("force_field", force_field)
    return mol, force_field


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", help="CSV of candidates")
    source.add_argument("--smiles", help="a single SMILES, for one-off checks")
    parser.add_argument("--name", default="ligand", help="name for --smiles")
    parser.add_argument("--id-column", default="chembl_id")
    parser.add_argument("--smiles-column", default="canonical_smiles")
    parser.add_argument("--filter-column")
    parser.add_argument("--filter-value", default="True")
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--max-attempts", type=int, default=3,
                        help="retries from random coordinates after the first failure")
    parser.add_argument("--embed-max-iterations", type=int, default=200,
                        help="bounds the work in one embedding attempt")
    parser.add_argument("--molecule-time-budget", type=float, default=20.0,
                        help="stop retrying a molecule after this many seconds")
    parser.add_argument("--progress-every", type=int, default=10,
                        help="print a progress line every N molecules")
    parser.add_argument("--slow-molecule-seconds", type=float, default=5.0,
                        help="name any molecule that takes at least this long")
    args = parser.parse_args()

    from rdkit import Chem, RDLogger
    from rdkit.Chem import Descriptors
    RDLogger.DisableLog("rdApp.*")

    if args.input:
        input_path = (REPO / args.input).resolve()
        rows = read_rows(input_path, args.id_column, args.smiles_column,
                         args.filter_column, args.filter_value)
        input_record = {
            "file": str(input_path.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha256_of(input_path),
            "filter": (f"{args.filter_column} == {args.filter_value}"
                       if args.filter_column else "none"),
        }
    else:
        rows = [(args.name, args.smiles)]
        input_record = {"file": "inline", "smiles": args.smiles}

    out_path = (REPO / args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    started = time.perf_counter()
    written, failures, force_fields = 0, [], {}
    timings: list[tuple[float, str]] = []
    writer = Chem.SDWriter(str(out_path))
    try:
        for index, (name, smiles) in enumerate(rows, start=1):
            # Timed per molecule: when a run takes far longer than the molecule
            # count suggests, the only useful question is which ones were slow,
            # and an aggregate total cannot answer it.
            molecule_started = time.perf_counter()
            mol, outcome = embed(smiles, name, args.seed, args.max_attempts,
                                 args.embed_max_iterations,
                                 args.molecule_time_budget)
            molecule_seconds = time.perf_counter() - molecule_started
            timings.append((molecule_seconds, name))

            if mol is None:
                failures.append({"id": name, "smiles": smiles, "reason": outcome,
                                 "seconds": round(molecule_seconds, 2)})
            else:
                writer.write(mol)
                written += 1
                force_fields[outcome] = force_fields.get(outcome, 0) + 1

            if molecule_seconds >= args.slow_molecule_seconds:
                print(f"  느림  {name}  {molecule_seconds:.1f}s", flush=True)
            if index % args.progress_every == 0 or index == len(rows):
                # Flushed deliberately: without it nothing reaches the log until
                # the run ends, and a long run looks indistinguishable from a
                # hung one.
                writer.flush()
                print(f"  진행  {index}/{len(rows)}"
                      f"  성공 {written}  실패 {len(failures)}"
                      f"  경과 {time.perf_counter() - started:.0f}s", flush=True)
    finally:
        writer.close()
    elapsed = time.perf_counter() - started

    # Read the file back: an SDF that RDKit cannot reopen will not dock either.
    reread = [m for m in Chem.SDMolSupplier(str(out_path), removeHs=False)
              if m is not None]
    weights = [Descriptors.MolWt(m) for m in reread]

    record = {
        "prepared_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input": input_record,
        "output": {
            "path": str(out_path.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha256_of(out_path),
        },
        "settings": {
            "embedding": "RDKit ETKDGv3",
            "seed": args.seed,
            "max_embedding_attempts": args.max_attempts,
            "embed_max_iterations": args.embed_max_iterations,
            "molecule_time_budget_seconds": args.molecule_time_budget,
            "conformers_per_molecule": 1,
            "hydrogens": "explicit, added before embedding",
        },
        "counts": {
            "requested": len(rows),
            "written": written,
            "failed": len(failures),
            "reread_ok": len(reread),
        },
        "force_field_used": force_fields,
        "molecular_weight": {
            "min": round(min(weights), 2) if weights else None,
            "median": round(sorted(weights)[len(weights) // 2], 2) if weights else None,
            "max": round(max(weights), 2) if weights else None,
        },
        "failures": failures,
        "timing_seconds": round(elapsed, 2),
        "seconds_per_molecule": round(elapsed / len(rows), 3) if rows else None,
        "slowest_molecules": [{"id": name, "seconds": round(seconds, 2)}
                              for seconds, name in sorted(timings, reverse=True)[:10]],
        "note": ("Neutral forms as given by the source SMILES; no pH-dependent "
                 "protonation was applied. GNINA searches ligand torsions, so "
                 "one starting conformer per molecule is sufficient."),
    }

    record_path = out_path.with_name(out_path.stem + "_preparation.json")
    record_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")

    print(f"입력      {len(rows)}개")
    print(f"3D 생성   {written}개 성공 / {len(failures)}개 실패"
          f"  ({elapsed:.1f}s, 분자당 {elapsed / max(len(rows), 1):.2f}s)")
    if timings:
        slowest = sorted(timings, reverse=True)[:3]
        print(f"가장 느림 " + ", ".join(f"{n} {s:.1f}s" for s, n in slowest))
    print(f"재읽기    {len(reread)}개")
    print(f"힘마당    {force_fields}")
    print(f"출력      {out_path.relative_to(REPO)}")
    print(f"기록      {record_path.relative_to(REPO)}")
    if failures:
        for failure in failures[:5]:
            print(f"  실패: {failure['id']}  {failure['reason']}")


if __name__ == "__main__":
    main()
