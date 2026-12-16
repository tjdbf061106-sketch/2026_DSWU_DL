"""Make a CUDA-built binary loadable, and print the library path it needs.

GNINA ships as a CUDA build and will not start without the CUDA runtime, on a
GPU machine or a CPU one. Colab sometimes has those libraries and sometimes
does not, and guessing which pip packages to install gets it wrong one library
at a time: the list here was missing cuFFT, which only surfaced after two
rounds of edits and a reinstall each time.

So nothing is guessed. ldd says which libraries are missing, the table maps a
library to the package that carries it, and the loop repeats until the binary
runs or stops making progress. The final search path goes to stdout; every
other message goes to stderr, so the caller can take the path directly.
"""
from __future__ import annotations

import argparse
import glob
import os
import subprocess
import sys

# 드라이버 라이브러리가 먼저입니다. 뒤에 두면 GNINA 가 바이너리로는 떠도
# 장치를 보지 못하고 CPU 로 열 배 느리게 돕니다.
PATTERNS = [
    "/usr/lib64-nvidia",
    "/usr/local/nvidia/lib64",
    "/usr/local/lib/python3*/dist-packages/nvidia/*/lib",
    "/usr/lib/python3*/dist-packages/nvidia/*/lib",
    "/usr/local/cuda*/lib64",
    "/usr/local/cuda*/targets/x86_64-linux/lib",
]

PACKAGES = {
    "libcudart": "nvidia-cuda-runtime-cu12",
    "libcublas": "nvidia-cublas-cu12",
    "libcublasLt": "nvidia-cublas-cu12",
    "libcudnn": "nvidia-cudnn-cu12",
    "libcufft": "nvidia-cufft-cu12",
    "libcurand": "nvidia-curand-cu12",
    "libcusolver": "nvidia-cusolver-cu12",
    "libcusparse": "nvidia-cusparse-cu12",
    "libcusparseLt": "nvidia-cusparselt-cu12",
    "libnvrtc": "nvidia-cuda-nvrtc-cu12",
    "libnvJitLink": "nvidia-nvjitlink-cu12",
    "libnccl": "nvidia-nccl-cu12",
    "libcupti": "nvidia-cuda-cupti-cu12",
    "libnvToolsExt": "nvidia-nvtx-cu12",
}


def say(*parts) -> None:
    print(*parts, file=sys.stderr, flush=True)


def search_path() -> str:
    found: list[str] = []
    for pattern in PATTERNS:
        for directory in sorted(glob.glob(pattern)):
            if os.path.isdir(directory) and directory not in found:
                found.append(directory)
    return ":".join(found)


def missing(binary: str, path: str) -> list[str]:
    environment = {**os.environ, "LD_LIBRARY_PATH": path}
    try:
        out = subprocess.run(["ldd", binary], capture_output=True, text=True,
                             env=environment)
    except OSError:
        return []
    return sorted({line.split("=>")[0].strip()
                   for line in out.stdout.splitlines() if "not found" in line})


def runs(binary: str, path: str) -> bool:
    environment = {**os.environ, "LD_LIBRARY_PATH": path}
    try:
        return subprocess.run([binary, "--version"], capture_output=True,
                              env=environment).returncode == 0
    except OSError:
        return False


def packages_for(libraries: list[str]) -> list[str]:
    wanted: list[str] = []
    for library in libraries:
        stem = library.split(".so")[0]
        package = PACKAGES.get(stem)
        if package and package not in wanted:
            wanted.append(package)
        elif not package:
            say(f"  어느 꾸러미에 있는지 모르는 라이브러리: {library}")
    return wanted


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary")
    parser.add_argument("--rounds", type=int, default=4)
    args = parser.parse_args()

    path = search_path()
    if runs(args.binary, path):
        say(f"  이미 실행됩니다 (라이브러리 경로 {path.count(':') + 1}개)")
        print(path)
        return 0

    for round_number in range(1, args.rounds + 1):
        gaps = missing(args.binary, path)
        if not gaps:
            break
        say(f"  [{round_number}] 없는 라이브러리: {', '.join(gaps)}")
        wanted = packages_for(gaps)
        if not wanted:
            say("  받을 꾸러미를 찾지 못했습니다.")
            break
        say(f"  [{round_number}] 설치: {' '.join(wanted)}")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *wanted])
        new_path = search_path()
        if new_path == path and missing(args.binary, new_path) == gaps:
            say("  설치해도 달라지지 않습니다.")
            break
        path = new_path

    if runs(args.binary, path):
        say("  실행 가능합니다.")
        print(path)
        return 0

    say("  아직 실행되지 않습니다. 남은 것:")
    for library in missing(args.binary, path):
        say(f"    {library}")
    print(path)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
