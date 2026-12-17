"""Prove GNINA is using the GPU, by measuring it rather than asking it.

Two hours of docking once ran on the CPU while every message on screen said
GPU. nvidia-smi was fine, the notebook said GPU, and the result file recorded
the flag that had been passed rather than what the binary did. The only
statement that was true was one line of GNINA's own output, which nobody read.

So this does not trust any single signal. It checks that a device exists, that
GNINA loads, that GNINA does not say it cannot see the device, and then docks
one molecule twice -- once as the run will be launched, once with --no_gpu --
and compares the clock. A GPU that is really being used finishes the CNN
rescoring several times faster. If the two times are the same, the GPU is not
being used, whatever the other signals say.

python -I scripts/21_check_gpu.py
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

REPO = Path(__file__).resolve().parent.parent

# GPU 가 CNN 재채점을 맡으면 적어도 이만큼은 빨라집니다. 이보다 못하면
# 장치를 잡았다는 말과 달리 실제로는 CPU 가 일하고 있는 것입니다.
MIN_SPEEDUP = 1.25


def say(text: str = "") -> None:
    print(text, flush=True)


def run(command: list[str], env: dict | None = None,
        timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True,
                          env=env, timeout=timeout, errors="replace")


def check_driver() -> dict:
    """장치가 보이는가. 없으면 여기서 끝입니다."""
    say("[1/5] 장치")
    if shutil.which("nvidia-smi") is None:
        say("      nvidia-smi 가 없습니다. 이 런타임에는 GPU 가 없습니다.")
        return {"present": False}
    out = run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total",
               "--format=csv,noheader"])
    if out.returncode != 0 or not out.stdout.strip():
        say("      nvidia-smi 가 장치를 보고하지 않습니다.")
        say(f"      {out.stderr.strip()[:200]}")
        return {"present": False}
    name, driver, memory = [p.strip() for p in out.stdout.strip().split(",")]
    say(f"      {name}  드라이버 {driver}  메모리 {memory}")
    return {"present": True, "name": name, "driver": driver, "memory": memory}


def resolve_libraries(binary: Path) -> str | None:
    """GNINA 가 뜨는 라이브러리 경로. 없는 것은 받아 옵니다."""
    say("[2/5] CUDA 라이브러리")
    out = run([sys.executable, "-I", str(REPO / "scripts/19_resolve_cuda_libs.py"),
               str(binary)], timeout=1800)
    for line in out.stderr.splitlines():
        say(f"      {line.strip()}")
    if out.returncode != 0:
        return None
    return out.stdout.strip()


def gnina_sees_device(binary: Path, env: dict) -> bool | None:
    """GNINA 자신이 장치를 본다고 말하는가.

    잘못된 입력을 주면 0 이 아닌 코드로 끝나지만, 그 전에 장치에 대한 말은
    합니다. 종료 코드가 아니라 그 문장을 읽습니다.
    """
    say("[3/5] GNINA 가 장치를 보는가")
    version = run([str(binary), "--version"], env=env)
    if version.returncode != 0:
        say("      GNINA 가 실행되지 않습니다.")
        return None
    say(f"      {version.stdout.strip().splitlines()[0]}")
    probe = run([str(binary), "-r", os.devnull, "-l", os.devnull], env=env)
    said = probe.stdout + probe.stderr
    if "No GPU detected" in said:
        say("      GNINA: No GPU detected  >>> CNN 재채점이 CPU 로 갑니다")
        return False
    say("      GNINA 가 장치를 보지 못한다는 말을 하지 않습니다")
    return True


def one_molecule(ligands: Path, work: Path) -> Path | None:
    """리간드 하나만 떼어냅니다. 시간을 재는 데 전부가 필요하지 않습니다."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    supplier = Chem.SDMolSupplier(str(ligands), removeHs=False)
    for mol in supplier:
        if mol is None:
            continue
        out = work / "one.sdf"
        writer = Chem.SDWriter(str(out))
        writer.write(mol)
        writer.close()
        return out
    return None


def time_docking(binary: Path, receptor: Path, reference: Path, ligand: Path,
                 out: Path, env: dict, use_gpu: bool, cpus: int,
                 exhaustiveness: int) -> tuple[float, str]:
    command = [str(binary), "-r", str(receptor), "-l", str(ligand),
               "--autobox_ligand", str(reference), "--autobox_add", "4.0",
               "--cpu", str(cpus), "--exhaustiveness", str(exhaustiveness),
               "--num_modes", "9", "--seed", "13", "--out", str(out)]
    if not use_gpu:
        command.insert(1, "--no_gpu")
    start = time.monotonic()
    result = run(command, env=env)
    elapsed = time.monotonic() - start
    if result.returncode != 0:
        return float("nan"), (result.stdout + result.stderr)[-400:]
    return elapsed, ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gnina-binary", default="/content/gnina")
    parser.add_argument("--receptor",
                        default="experiment/receptor/6N7A_B_receptor.pdb")
    parser.add_argument("--reference",
                        default="experiment/receptor/6N7A_B_KEV_reference.sdf")
    parser.add_argument("--ligands", default="experiment/docking/docking_set.sdf")
    parser.add_argument("--cpu", type=int, default=0,
                        help="0 이면 이 기계의 코어 수")
    parser.add_argument("--exhaustiveness", type=int, default=4)
    parser.add_argument("--skip-timing", action="store_true",
                        help="시간 비교를 건너뜁니다. 빠르지만 증명이 약해집니다.")
    args = parser.parse_args()

    binary = Path(args.gnina_binary)
    cpus = args.cpu or (os.cpu_count() or 2)
    verdict = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S")}

    say("GNINA 가 GPU 를 쓰는지 확인합니다. 신호 하나만 믿지 않습니다.\n")

    device = check_driver()
    verdict["device"] = device
    if not device["present"]:
        say("\n판정: GPU 없음. CPU 로 돌리면 분자당 약 86초입니다.")
        return 2

    if not binary.exists():
        say(f"\n[2/5] GNINA 를 찾지 못했습니다: {binary}")
        say("판정: 확인 불가. --gnina-binary 로 경로를 주십시오.")
        return 3

    libraries = resolve_libraries(binary)
    if libraries is None:
        say("\n판정: GNINA 가 실행되지 않습니다.")
        return 3
    env = {**os.environ,
           "LD_LIBRARY_PATH": f"{libraries}:{os.environ.get('LD_LIBRARY_PATH', '')}"}

    sees = gnina_sees_device(binary, env)
    verdict["gnina_sees_device"] = sees
    if sees is not True:
        say("\n판정: GPU 가 있는데 GNINA 가 못 봅니다. 이대로 돌리면 CPU 입니다.")
        return 4

    if args.skip_timing:
        say("\n[4/5] 시간 비교 건너뜀")
        say("판정: 신호는 모두 GPU 입니다. 다만 재보지는 않았습니다.")
        return 0

    say("[4/5] 같은 분자를 GPU 와 CPU 로 각각 도킹")
    receptor, reference = REPO / args.receptor, REPO / args.reference
    ligands = REPO / args.ligands
    for path in (receptor, reference, ligands):
        if not path.exists():
            say(f"      입력이 없습니다: {path}")
            say("\n판정: 시간을 재지 못했습니다. 신호만으로는 보장 못 합니다.")
            return 5

    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        ligand = one_molecule(ligands, work)
        if ligand is None:
            say("      리간드를 읽지 못했습니다.")
            return 5
        gpu_seconds, gpu_error = time_docking(
            binary, receptor, reference, ligand, work / "gpu.sdf", env,
            True, cpus, args.exhaustiveness)
        if gpu_error:
            say(f"      GPU 실행 실패: {gpu_error}")
            return 5
        say(f"      GPU   {gpu_seconds:6.1f}초")
        cpu_seconds, cpu_error = time_docking(
            binary, receptor, reference, ligand, work / "cpu.sdf", env,
            False, cpus, args.exhaustiveness)
        if cpu_error:
            say(f"      CPU 실행 실패: {cpu_error}")
            return 5
        say(f"      CPU   {cpu_seconds:6.1f}초")

    speedup = cpu_seconds / gpu_seconds if gpu_seconds else float("nan")
    verdict.update({"gpu_seconds": round(gpu_seconds, 1),
                    "cpu_seconds": round(cpu_seconds, 1),
                    "speedup": round(speedup, 2),
                    "min_speedup": MIN_SPEEDUP})

    say(f"\n[5/5] 판정   {speedup:.2f}배 (기준 {MIN_SPEEDUP}배)")
    out = REPO / "experiment/docking/gpu_check.json"
    out.parent.mkdir(parents=True, exist_ok=True)

    if speedup >= MIN_SPEEDUP:
        verdict["passed"] = True
        say(f"\nGPU 를 실제로 쓰고 있습니다. 분자당 약 {gpu_seconds:.0f}초.")
        say(f"전체 479개 중 남은 339개면 약 {339 * gpu_seconds / 3600:.1f}시간.")
    else:
        verdict["passed"] = False
        say("\nGPU 가 잡혀 있다고 나오지만 CPU 와 같은 속도입니다.")
        say("이대로 돌리면 GPU 없이 도는 것과 다르지 않습니다.")

    out.write_text(json.dumps(verdict, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    say(f"기록  experiment/docking/gpu_check.json")
    return 0 if verdict["passed"] else 6


if __name__ == "__main__":
    raise SystemExit(main())
