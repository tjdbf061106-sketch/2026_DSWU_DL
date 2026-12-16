"""Dock a ligand set in chunks, keeping finished chunks outside the session.

A Colab runtime ends without warning and takes /content with it. One GNINA
call over the whole set means the only copy of two hours of work lives on a
disk that disappears; that is how 74 of 346 ligands were lost here. Docking in
chunks and copying each finished chunk to a directory that outlives the
session makes a disconnect cost the chunk in flight, and makes the next
session resume instead of restart -- on whatever backend it gets, so the work
can cross a GPU quota reset rather than wait for one.

This runs from a terminal on purpose. The notebook that held this logic kept
serving a cached copy of itself after the fix was pushed, which cost more time
than the bug did.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SUFFIXES = ("_poses.sdf", "_scores.csv", "_docking_result.json")
MANIFEST = "_ligands.txt"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def read_molecules(path: Path):
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    return [m for m in Chem.SDMolSupplier(str(path), removeHs=False) if m]


def write_molecules(molecules, path: Path) -> None:
    from rdkit import Chem
    writer = Chem.SDWriter(str(path))
    for molecule in molecules:
        writer.write(molecule)
    writer.close()


def names(molecules) -> str:
    return "\n".join(m.GetProp("_Name") for m in molecules) + "\n"


def same_ligands(backup: Path, stem: str, chunk) -> bool:
    """백업의 묶음이 지금 돌리려는 리간드와 같은지 본다.

    후보 수를 바꾸면 전체 목록이 길어지고 묶음 경계가 밀립니다. 이름을 확인
    하지 않으면 chunk003 은 끝났다고 건너뛰는데 그 안의 리간드는 지난번과
    달라서, 도킹하지 않은 것을 도킹했다고 기록하게 됩니다.
    """
    manifest = backup / f"{stem}{MANIFEST}"
    if not manifest.exists():
        return False   # 이름을 적기 전에 만든 백업이면 믿지 않는다
    return manifest.read_text(encoding="utf-8") == names(chunk)


def minutes(seconds: float) -> str:
    return f"{seconds / 60:.0f}분" if seconds >= 60 else f"{seconds:.0f}초"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ligands", default="experiment/docking/docking_set.sdf")
    parser.add_argument("--backup", default="/content/drive/MyDrive/jak1_docking",
                        help="세션이 끝나도 남는 곳. 비우면 백업하지 않습니다.")
    parser.add_argument("--chunk-size", type=int, default=20)
    parser.add_argument("--gnina-binary", default="/content/gnina")
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--cpu", type=int, default=2)
    parser.add_argument("--exhaustiveness", type=int, default=4)
    parser.add_argument("--stop-after", type=int, default=0,
                        help="이만큼 리간드를 끝내면 멈춥니다. 0이면 끝까지.")
    args = parser.parse_args()

    ligands = REPO / args.ligands
    if not ligands.exists():
        print(f"리간드 파일이 없습니다: {args.ligands}")
        return 1

    out_dir = REPO / "experiment" / "docking"
    backup = Path(args.backup) if args.backup else None
    if backup:
        try:
            backup.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            print(f"백업 폴더를 만들지 못했습니다: {error}")
            print("구글 드라이브가 마운트되지 않았습니다. 노트북에서 먼저:")
            print("  from google.colab import drive; drive.mount('/content/drive')")
            return 1

    molecules = read_molecules(ligands)
    size = args.chunk_size
    chunks = [molecules[i:i + size] for i in range(0, len(molecules), size)]

    print(f"리간드 {len(molecules)}개를 {size}개씩 {len(chunks)}묶음")
    print(f"백업    {backup if backup else '하지 않음'}")
    print(f"설정    cpu {args.cpu}, exhaustiveness {args.exhaustiveness}, "
          f"gpu {'예' if args.gpu else '아니오'}\n")

    started = time.time()
    finished = 0      # 이번 세션에서 실제로 도킹한 수
    covered = 0       # 건너뛴 것까지 포함한 누적
    realigned = 0     # 백업과 리간드가 달라 다시 돈 묶음

    for index, chunk in enumerate(chunks):
        stem = f"chunk{index:03d}"
        label = f"[{index + 1}/{len(chunks)}] {stem}"

        if backup and (backup / f"{stem}_poses.sdf").exists():
            if same_ligands(backup, stem, chunk):
                for suffix in SUFFIXES:
                    source = backup / f"{stem}{suffix}"
                    if source.exists():
                        shutil.copy(source, out_dir / f"{stem}{suffix}")
                covered += len(chunk)
                print(f"{label}  이미 끝남, 건너뜀  ({covered}/{len(molecules)})",
                      flush=True)
                continue
            print(f"{label}  백업의 리간드가 다릅니다 — 다시 돕니다", flush=True)
            realigned += 1

        chunk_sdf = out_dir / f"{stem}.sdf"
        write_molecules(chunk, chunk_sdf)

        command = [sys.executable, "-u", "-I",
                   str(REPO / "scripts" / "06_dock_gnina.py"), "--quiet",
                   "--ligands", str(chunk_sdf.relative_to(REPO)),
                   "--gnina-binary", args.gnina_binary,
                   "--cpu", str(args.cpu),
                   "--exhaustiveness", str(args.exhaustiveness)]
        if args.gpu:
            command.append("--gpu")

        chunk_started = time.time()
        code = subprocess.run(command, cwd=REPO).returncode
        if code != 0:
            print(f"\n{label} 에서 도킹이 실패했습니다 (종료 코드 {code}).")
            print(f"여기까지 {covered}개는 백업에 남아 있습니다.")
            return 1

        if backup:
            for suffix in SUFFIXES:
                source = out_dir / f"{stem}{suffix}"
                if source.exists():
                    shutil.copy(source, backup / f"{stem}{suffix}")
            (backup / f"{stem}{MANIFEST}").write_text(names(chunk),
                                                      encoding="utf-8")

        finished += len(chunk)
        covered += len(chunk)
        per = (time.time() - started) / finished
        left = (len(molecules) - covered) * per
        print(f"{label}  {minutes(time.time() - chunk_started)}  "
              f"{covered}/{len(molecules)}  분자당 {per:.0f}초  "
              f"남은 시간 {minutes(left)}", flush=True)

        if args.stop_after and covered >= args.stop_after:
            print(f"\n{args.stop_after}개에 도달해 멈춥니다.")
            break

    print(f"\n이번 세션 {finished}개, 누적 {covered}/{len(molecules)}개, "
          f"{minutes(time.time() - started)}")
    if realigned:
        print(f"묶음 {realigned}개는 백업과 리간드가 달라 다시 돌았습니다. "
              "후보 수를 바꾸면 경계가 밀립니다.")
    if backup:
        kept = len(list(backup.glob("*_poses.sdf")))
        print(f"백업에 묶음 {kept}개가 있습니다. 끊겨도 다시 실행하면 이어서 합니다.")
    print("\n결과를 읽으려면:")
    print("  python -I scripts/14_read_docking_poses.py "
          "--poses experiment/docking/chunk*_poses.sdf")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
