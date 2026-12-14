"""Record the actual execution environment and verify local inputs.

Run before any screening job so that the hardware, package versions, external
tools, and input-file hashes behind a result can be reproduced later. This
script only measures the machine; it produces no predictions and no candidates.

    python scripts/check_environment.py
    python scripts/check_environment.py --output experiment/run_environment.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as md
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Packages the committed scripts import. Missing ones are reported, not installed.
CORE_PACKAGES = ["rdkit", "numpy", "pandas", "matplotlib", "scikit-learn", "PyYAML", "psutil"]
OPTIONAL_PACKAGES = ["torch", "admet-ai", "chemprop"]

# Inputs that live outside Git. Absence is reported as a status, never as an error.
EXPECTED_INPUTS = [
    "data/chembl/chembl_37_id_smiles.zip",
    "data/teacher_example_zip/delaney-processed.csv",
    "data/receptor/protein.pdb",
    "data/receptor/ligand.sdf",
]


def package_versions(names: list[str]) -> dict[str, str]:
    found = {}
    for name in names:
        try:
            found[name] = md.version(name)
        except md.PackageNotFoundError:
            found[name] = "not installed"
    return found


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(chunk):
            digest.update(block)
    return digest.hexdigest()


def hardware() -> dict:
    info = {
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
    }
    try:
        import psutil

        info["logical_cores"] = psutil.cpu_count(logical=True)
        info["physical_cores"] = psutil.cpu_count(logical=False)
        info["total_ram_gb"] = round(psutil.virtual_memory().total / 1024**3, 2)
        info["available_ram_gb"] = round(psutil.virtual_memory().available / 1024**3, 2)
    except ImportError:
        info["psutil"] = "not installed; CPU and RAM not measured"
    return info


def accelerators() -> dict:
    info = {}
    try:
        import torch

        info["torch_version"] = torch.__version__
        info["cuda_available"] = torch.cuda.is_available()
        info["cuda_device_count"] = torch.cuda.device_count() if torch.cuda.is_available() else 0
    except ImportError:
        info["torch"] = "not installed"
    info["nvidia_smi"] = "found" if shutil.which("nvidia-smi") else "not found"
    return info


def external_tools() -> dict:
    tools = {}
    for name, probe in (("docker", ["docker", "--version"]), ("git", ["git", "--version"])):
        executable = shutil.which(name)
        if not executable:
            tools[name] = "not found on PATH"
            continue
        try:
            result = subprocess.run(probe, capture_output=True, text=True, encoding="utf-8",
                                    errors="replace", timeout=30, check=False)
            tools[name] = result.stdout.strip() or result.stderr.strip() or "found"
        except (OSError, subprocess.SubprocessError) as error:
            tools[name] = f"found but failed to run: {error}"
    # GNINA runs through Docker in this project; record whether the image is present.
    if tools.get("docker", "").startswith("Docker"):
        result = subprocess.run(
            ["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=60, check=False,
        )
        images = [line for line in result.stdout.splitlines() if "gnina" in line]
        tools["gnina_docker_images"] = images or "no gnina image found"
    return tools


def inputs() -> list[dict]:
    records = []
    for relative in EXPECTED_INPUTS:
        path = REPO_ROOT / relative
        if path.is_file():
            records.append({
                "path": relative,
                "status": "present",
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
            })
        else:
            records.append({"path": relative, "status": "missing", "size_bytes": None, "sha256": None})
    return records


def git_state() -> dict:
    def run(*args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True,
            encoding="utf-8", errors="replace", check=False,
        )
        return (result.stdout or "").strip() if result.returncode == 0 else "unavailable"

    return {
        "commit": run("rev-parse", "HEAD"),
        "branch": run("rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": bool(run("status", "--porcelain")),
        "remote": run("remote", "get-url", "origin"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the report as JSON to this path.")
    args = parser.parse_args()

    report = {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repo_root": str(REPO_ROOT),
        "hardware": hardware(),
        "accelerators": accelerators(),
        "core_packages": package_versions(CORE_PACKAGES),
        "optional_packages": package_versions(OPTIONAL_PACKAGES),
        "external_tools": external_tools(),
        "local_inputs": inputs(),
        "git": git_state(),
    }

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"Environment report written to {args.output}")
    else:
        print(text)

    missing_core = [name for name, version in report["core_packages"].items() if version == "not installed"]
    missing_inputs = [row["path"] for row in report["local_inputs"] if row["status"] == "missing"]
    if missing_core:
        print(f"\nMissing core packages: {', '.join(missing_core)}", file=sys.stderr)
    if missing_inputs:
        print(f"Missing local inputs: {', '.join(missing_inputs)}", file=sys.stderr)


if __name__ == "__main__":
    main()
