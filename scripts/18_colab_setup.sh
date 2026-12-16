#!/usr/bin/env bash
# Set up a fresh Colab runtime and dock, resuming from Google Drive.
#
# This exists because the notebook kept serving a cached copy of itself: a fix
# pushed to the repository did not reach the browser, and the same traceback
# came back twice from code that no longer existed. A terminal always reads
# what git just fetched, so the setup lives here instead.
#
# Everything here is safe to run again. The repository is updated rather than
# re-cloned, GNINA is downloaded only if missing, and docking skips any chunk
# already backed up.
set -euo pipefail

REPO_URL=https://github.com/tjdbf061106-sketch/2026_DSWU_DL
WORK=/content/2026_DSWU_DL
GNINA=/content/gnina
GNINA_URL=https://github.com/gnina/gnina/releases/download/v1.3.3/gnina.cuda12.8.static
BACKUP=${BACKUP:-/content/drive/MyDrive/jak1_docking}
CANDIDATES=${CANDIDATES:-267}
EXHAUSTIVENESS=${EXHAUSTIVENESS:-4}

echo "=== 1/6  저장소 ==="
if [ -d "$WORK/.git" ]; then
  git -C "$WORK" fetch -q origin main
  git -C "$WORK" reset -q --hard origin/main
else
  git clone --depth 1 -q "$REPO_URL" "$WORK"
fi
cd "$WORK"
git log --oneline -1

echo
echo "=== 2/6  파이썬 꾸러미 ==="
pip install -q rdkit pandas
python3 -c "import rdkit, pandas; print('rdkit, pandas 준비됨')"

echo
echo "=== 3/6  GNINA ==="
if [ ! -x "$GNINA" ]; then
  wget -q --show-progress -O "$GNINA" "$GNINA_URL"
  chmod +x "$GNINA"
fi
ls -lh "$GNINA" | awk '{print "  " $5 "  " $9}'

# 드라이버 라이브러리가 먼저입니다. 이것이 뒤에 있으면 GNINA 는 바이너리로는
# 뜨지만 GPU 를 보지 못하고, CPU 로 열 배 느리게 돕니다.
LIBS=$(python3 - <<'PYEOF'
import glob, os
patterns = ['/usr/lib64-nvidia', '/usr/local/nvidia/lib64',
            '/usr/local/lib/python3*/dist-packages/nvidia/*/lib',
            '/usr/lib/python3*/dist-packages/nvidia/*/lib',
            '/usr/local/cuda*/lib64',
            '/usr/local/cuda*/targets/x86_64-linux/lib']
found = []
for pattern in patterns:
    for directory in sorted(glob.glob(pattern)):
        if os.path.isdir(directory) and directory not in found:
            found.append(directory)
print(':'.join(found))
PYEOF
)
export LD_LIBRARY_PATH="$LIBS:${LD_LIBRARY_PATH:-}"

if "$GNINA" --version > /dev/null 2>&1; then
  "$GNINA" --version | head -1
else
  echo "  GNINA 를 실행할 수 없습니다. 없는 라이브러리:"
  ldd "$GNINA" | grep -i 'not found' || true
  exit 1
fi

if "$GNINA" -r /dev/null -l /dev/null 2>&1 | grep -q 'No GPU detected'; then
  GPU_FLAG=""
  echo "  GPU 없음 — CPU 로 돕니다 (분자당 약 75초)"
else
  GPU_FLAG="--gpu"
  echo "  GPU 사용 (분자당 약 45~70초)"
fi

CPUS=$(nproc)
echo "  CPU ${CPUS}개"

echo
echo "=== 4/6  도킹 대상 ==="
python3 -u -I scripts/12_build_docking_set.py --novel "$CANDIDATES"
python3 -u -I scripts/05_prepare_ligands.py \
  --input experiment/docking/docking_set.csv \
  --output experiment/docking/docking_set.sdf --progress-every 25

echo
echo "=== 5/6  재도킹 검증 ==="
# 통과하지 못하면 점수를 읽을 수 없으므로 여기서 멈춥니다.
python3 -u -I scripts/06_dock_gnina.py --validate \
  --gnina-binary "$GNINA" $GPU_FLAG \
  --cpu "$CPUS" --exhaustiveness "$EXHAUSTIVENESS"

echo
echo "=== 6/6  도킹 ==="
python3 -u -I scripts/17_dock_in_chunks.py \
  --gnina-binary "$GNINA" $GPU_FLAG \
  --cpu "$CPUS" --exhaustiveness "$EXHAUSTIVENESS" \
  --backup "$BACKUP"
