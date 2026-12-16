"""Dock ligands into the prepared JAK1 receptor with GNINA, under Docker.

Two modes, and the order matters.

``--validate`` redocks the co-crystal ligand.  Its answer is already known
from the crystal structure, so the RMSD between the top pose and the deposited
one says whether the receptor, the search box and the scoring function are set
up correctly.  Under 2.0 A is the usual bar.  If this fails, every score on
every candidate is meaningless, and no amount of candidate docking will show
it -- GNINA returns confident-looking numbers either way.

``--ligands`` docks candidates and writes one row per molecule with the poses
kept for inspection.

GNINA ships as a Docker image, so Docker must be installed and the image
pulled first::

    docker pull gnina/gnina:v1.3.3

Then::

    python -I scripts/06_dock_gnina.py --validate
    python -I scripts/06_dock_gnina.py --ligands experiment/docking/ligands_logS_pass.sdf
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
IMAGE = "gnina/gnina:v1.3.3"

RECEPTOR = "experiment/receptor/6N7A_B_receptor.pdb"
CRYSTAL_LIGAND = "experiment/receptor/6N7A_B_KEV_reference.sdf"
REDOCK_INPUT = "experiment/docking/KEV_regenerated.sdf"

# GNINA writes these as SDF properties on every pose it returns.
POSE_PROPERTIES = ("CNNscore", "CNNaffinity", "minimizedAffinity",
                   "CNN_VS", "minimizedRMSD")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def require_runtime(binary: str | None, gpu: bool) -> dict:
    """Settle how GNINA will be invoked, and fail now rather than mid-run.

    Two ways in, one set of docking parameters. Locally GNINA ships only as a
    container image; on a GPU host -- Colab, say -- the release binary runs
    directly and the CNN rescoring that gives GNINA its advantage is actually
    affordable. Both paths go through the same argument list below, so a run
    on either can be compared with a run on the other.
    """
    if binary:
        path = Path(binary)
        resolved = shutil.which(binary) if not path.exists() else str(path)
        if resolved is None:
            raise SystemExit(f"gnina binary not found: {binary}")
        version = subprocess.run([resolved, "--version"], capture_output=True,
                                 text=True, encoding="utf-8", errors="replace")
        if version.returncode != 0:
            detail = version.stderr.strip()
            # The release build named "static" still loads the CUDA runtime
            # dynamically, and the usual failure is that those .so files are
            # installed but not on the search path -- which is not a driver
            # problem, and saying so sends people to the wrong place.
            hint = ("  A CUDA build needs a matching driver; check nvidia-smi."
                    if "driver" in detail.lower() else
                    "  If a shared library is missing, it is on the machine but\n"
                    "  not on the search path: find the directory holding it and\n"
                    "  add it to LD_LIBRARY_PATH, then try again.\n"
                    "  On Colab the CUDA runtime ships with PyTorch, under\n"
                    "  /usr/local/lib/python3*/dist-packages/nvidia/*/lib.")
            raise SystemExit(f"{resolved} --version failed:\n{detail}\n{hint}")
        return {"mode": "binary", "binary": resolved, "gpu": gpu,
                "gnina_version": (version.stdout or "").strip().splitlines()[0]
                if version.stdout else ""}

    if shutil.which("docker") is None:
        raise SystemExit(
            "docker not found on PATH, and no --gnina-binary given.\n"
            "  Either install Docker Desktop and: docker pull " + IMAGE + "\n"
            "  or pass --gnina-binary with a GNINA release build.")
    probe = subprocess.run(["docker", "image", "inspect", IMAGE],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    if probe.returncode != 0:
        raise SystemExit(f"image {IMAGE} is not present locally.\n"
                         f"  run: docker pull {IMAGE}")
    version = subprocess.run(["docker", "--version"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
    return {"mode": "docker", "gpu": False,
            "docker_version": (version.stdout or "").strip(), "image": IMAGE}


def run_gnina(receptor: str, ligands: str, autobox: str, out_sdf: Path,
              *, runtime: dict, cpu: int, exhaustiveness: int, num_modes: int,
              seed: int, autobox_padding: float, log_stem: Path,
              echo: bool = True, extra: tuple[str, ...] = ()) -> dict:
    """One GNINA run, container or binary, with identical docking parameters."""
    out_sdf.unlink(missing_ok=True)
    use_gpu = bool(runtime.get("gpu"))

    if runtime["mode"] == "binary":
        # Paths stay as they are; the binary sees the real filesystem.
        prefix = [runtime["binary"]]
        def at(p): return str(REPO / p)
        out_arg = str(out_sdf)
    else:
        mount = f"type=bind,src={REPO},dst=/work"
        prefix = ["docker", "run", "--pull=never", "--rm",
                  f"--cpus={cpu}", "--mount", mount, IMAGE, "gnina"]
        def at(p): return f"/work/{p}"
        out_arg = f"/work/{out_sdf.relative_to(REPO).as_posix()}"

    command = prefix + list(extra) + [
        "-r", at(receptor),
        "-l", at(ligands),
        "--autobox_ligand", at(autobox),
        "--autobox_add", str(autobox_padding),
        "--cpu", str(cpu),
        "--exhaustiveness", str(exhaustiveness),
        "--num_modes", str(num_modes),
        "--seed", str(seed),
        "--out", out_arg,
    ]
    if not use_gpu:
        command.insert(len(prefix), "--no_gpu")
    started = time.perf_counter()
    # Docking hundreds of ligands takes hours, so the output is echoed as it
    # arrives rather than captured and handed over at the end. Capturing it
    # left the screen blank for the whole run, which gives a person no way to
    # tell slow progress from a hung process -- the one thing they need to
    # know while they decide whether to keep waiting. The logs are still
    # written in full; they are just no longer the only copy.
    out_lines: list[str] = []
    err_lines: list[str] = []

    def drain(stream, sink, echo):
        for line in stream:
            sink.append(line)
            if echo:
                print(line, end="", flush=True)
        stream.close()

    process = subprocess.Popen(command, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True,
                               encoding="utf-8", errors="replace", bufsize=1)
    readers = [
        threading.Thread(target=drain, args=(process.stdout, out_lines, echo)),
        threading.Thread(target=drain, args=(process.stderr, err_lines, echo)),
    ]
    for reader in readers:
        reader.start()
    returncode = process.wait()
    for reader in readers:
        reader.join()
    elapsed = time.perf_counter() - started

    log_stem.with_suffix(".stdout.log").write_text(
        "".join(out_lines), encoding="utf-8")
    log_stem.with_suffix(".stderr.log").write_text(
        "".join(err_lines), encoding="utf-8")

    # Asking for the GPU is not the same as getting it. Recording the flag as
    # though it were the outcome is how a CPU-only run was taken for a GPU one
    # for two hours; GNINA says plainly when it found no device, so read that.
    said = "".join(out_lines) + "".join(err_lines)
    gpu_refused = "No GPU detected" in said
    gpu_used = use_gpu and not gpu_refused

    return {
        "command": " ".join(command),
        "returncode": returncode,
        "seconds": round(elapsed, 2),
        "settings": {"cpu": cpu, "exhaustiveness": exhaustiveness,
                     "num_modes": num_modes, "seed": seed,
                     "autobox_add": autobox_padding,
                     "gpu_requested": use_gpu, "gpu_used": gpu_used,
                     "extra": list(extra)},
        "warning": ("GNINA reported no GPU; CNN scoring ran on CPU"
                    if gpu_refused else None),
    }


def read_poses(sdf_path: Path) -> list:
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    supplier = Chem.SDMolSupplier(str(sdf_path), removeHs=False, sanitize=False)
    return [mol for mol in supplier if mol is not None]


def pose_scores(mol) -> dict:
    scores = {}
    for prop in POSE_PROPERTIES:
        if mol.HasProp(prop):
            try:
                scores[prop] = float(mol.GetProp(prop))
            except ValueError:
                scores[prop] = mol.GetProp(prop)
    return scores


def symmetry_corrected_rmsd(reference_sdf: Path, pose) -> float | None:
    """RMSD to the crystal pose, allowing for chemically equivalent atoms.

    Atom-order RMSD would report a large error for a ring flipped onto itself,
    which is the same pose.  GetBestRMS enumerates the symmetry mappings.
    """
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem
    RDLogger.DisableLog("rdApp.*")

    reference = next(iter(Chem.SDMolSupplier(str(reference_sdf), removeHs=True,
                                             sanitize=True)), None)
    if reference is None:
        return None
    probe = Chem.RemoveHs(Chem.Mol(pose))
    try:
        Chem.SanitizeMol(probe)
        # Same molecule, possibly different atom order: match on the template.
        probe = AllChem.AssignBondOrdersFromTemplate(reference, probe)
        return round(AllChem.GetBestRMS(probe, reference), 3)
    except Exception:
        return None


def validate(args, runtime: dict) -> dict:
    out_dir = (REPO / args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_sdf = out_dir / "redock_KEV_poses.sdf"

    run = run_gnina(RECEPTOR, REDOCK_INPUT, CRYSTAL_LIGAND, out_sdf,
                    runtime=runtime, echo=not args.quiet,
                    extra=tuple(args.gnina_arg),
                    cpu=args.cpu, exhaustiveness=args.exhaustiveness,
                    num_modes=args.num_modes, seed=args.seed,
                    autobox_padding=args.autobox_add,
                    log_stem=out_dir / "redock_KEV")

    poses = read_poses(out_sdf) if run["returncode"] == 0 and out_sdf.exists() else []
    crystal = REPO / CRYSTAL_LIGAND
    ranked = []
    for rank, pose in enumerate(poses, start=1):
        ranked.append({"rank": rank,
                       "rmsd_to_crystal_angstrom": symmetry_corrected_rmsd(crystal, pose),
                       **pose_scores(pose)})

    top = ranked[0] if ranked else None
    best = min((p for p in ranked if p["rmsd_to_crystal_angstrom"] is not None),
               key=lambda p: p["rmsd_to_crystal_angstrom"], default=None)
    top_rmsd = top["rmsd_to_crystal_angstrom"] if top else None

    return {
        "mode": "redocking_validation",
        "question": ("Does GNINA reproduce the deposited pose of the "
                     "co-crystal ligand from a regenerated 3D conformer?"),
        "receptor": {"path": RECEPTOR, "sha256": sha256_of(REPO / RECEPTOR)},
        "crystal_pose": {"path": CRYSTAL_LIGAND, "sha256": sha256_of(crystal)},
        "docked_input": {"path": REDOCK_INPUT,
                         "sha256": sha256_of(REPO / REDOCK_INPUT)},
        "run": run,
        "poses": ranked,
        "top_pose_rmsd_angstrom": top_rmsd,
        "best_pose_rmsd_angstrom": (best["rmsd_to_crystal_angstrom"]
                                    if best else None),
        "best_pose_rank": best["rank"] if best else None,
        "pass_threshold_angstrom": args.rmsd_threshold,
        "passed": (top_rmsd is not None and top_rmsd <= args.rmsd_threshold),
    }


def dock_candidates(args, runtime: dict) -> dict:
    ligands = Path(args.ligands)
    ligand_rel = ligands.as_posix()
    out_dir = (REPO / args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = ligands.stem
    out_sdf = out_dir / f"{stem}_poses.sdf"

    run = run_gnina(RECEPTOR, ligand_rel, CRYSTAL_LIGAND, out_sdf,
                    runtime=runtime, echo=not args.quiet,
                    extra=tuple(args.gnina_arg),
                    cpu=args.cpu, exhaustiveness=args.exhaustiveness,
                    num_modes=args.num_modes, seed=args.seed,
                    autobox_padding=args.autobox_add,
                    log_stem=out_dir / stem)

    poses = read_poses(out_sdf) if run["returncode"] == 0 and out_sdf.exists() else []

    # GNINA emits num_modes poses per input ligand, in input order; keep the
    # best-scoring pose per molecule, identified by its name.
    best_by_name: dict[str, dict] = {}
    for pose in poses:
        name = pose.GetProp("_Name") if pose.HasProp("_Name") else "unnamed"
        scores = pose_scores(pose)
        key = scores.get("CNNaffinity")
        current = best_by_name.get(name)
        if current is None or (key is not None and key > current.get("CNNaffinity", float("-inf"))):
            best_by_name[name] = {"chembl_id": name, **scores}

    rows = sorted(best_by_name.values(),
                  key=lambda r: r.get("CNNaffinity", float("-inf")), reverse=True)
    csv_path = out_dir / f"{stem}_scores.csv"
    if rows:
        columns = ["chembl_id"] + [c for c in POSE_PROPERTIES
                                   if any(c in row for row in rows)]
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    return {
        "mode": "candidate_docking",
        "receptor": {"path": RECEPTOR, "sha256": sha256_of(REPO / RECEPTOR)},
        "autobox_reference": {"path": CRYSTAL_LIGAND},
        "ligands": {"path": ligand_rel, "sha256": sha256_of(REPO / ligands)},
        "run": run,
        "counts": {"poses_returned": len(poses), "molecules_scored": len(rows)},
        "scores_csv": str(csv_path.relative_to(REPO)).replace("\\", "/"),
        "poses_sdf": str(out_sdf.relative_to(REPO)).replace("\\", "/"),
        "note": ("CNNaffinity is GNINA's predicted binding affinity (higher is "
                 "stronger); it is a model estimate, not a measurement."),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate", action="store_true",
                      help="redock the co-crystal ligand and report RMSD")
    mode.add_argument("--ligands", help="SDF of prepared candidates")
    parser.add_argument("--output-dir", default="experiment/docking")
    parser.add_argument("--cpu", type=int, default=4)
    parser.add_argument("--exhaustiveness", type=int, default=8)
    parser.add_argument("--num-modes", type=int, default=9)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--autobox-add", type=float, default=4.0)
    parser.add_argument("--gnina-arg", action="append", default=[],
                        help="passed straight to GNINA; repeatable. Join "
                             "the value with '=' or a leading dash is read as "
                             "the next option: --gnina-arg=--cnn "
                             "--gnina-arg=fast")
    parser.add_argument("--quiet", action="store_true",
                        help="do not echo GNINA's output while it runs; the "
                             "log files are written either way")
    parser.add_argument("--gnina-binary", default=None,
                        help="path to a GNINA release build; without it the "
                             "container image is used")
    parser.add_argument("--gpu", action="store_true",
                        help="let GNINA use the GPU (binary mode only); CNN "
                             "rescoring is what makes this worth having")
    parser.add_argument("--rmsd-threshold", type=float, default=2.0)
    args = parser.parse_args()

    runtime = require_runtime(args.gnina_binary, args.gpu)
    result = validate(args, runtime) if args.validate else dock_candidates(args, runtime)
    result["docked_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result["environment"] = runtime

    out_dir = (REPO / args.output_dir).resolve()
    name = "redock_KEV_result.json" if args.validate else \
        f"{Path(args.ligands).stem}_docking_result.json"
    record_path = out_dir / name
    record_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")

    if result["run"]["returncode"] != 0:
        print(f"GNINA 실패 (returncode {result['run']['returncode']})"
              f" — 로그를 확인하세요: {out_dir}")
    elif args.validate:
        print(f"재도킹 검증  상위 포즈 RMSD {result['top_pose_rmsd_angstrom']} A"
              f"  (기준 {args.rmsd_threshold} A)"
              f"  → {'통과' if result['passed'] else '실패'}")
        print(f"             최소 RMSD {result['best_pose_rmsd_angstrom']} A"
              f" (순위 {result['best_pose_rank']})")
    else:
        print(f"도킹 완료  분자 {result['counts']['molecules_scored']}개"
              f"  포즈 {result['counts']['poses_returned']}개"
              f"  ({result['run']['seconds']}s)")
        print(f"점수       {result['scores_csv']}")
    print(f"기록       {record_path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
