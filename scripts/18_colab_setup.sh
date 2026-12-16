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

# 화면에 찍으면서 로그 파일에도 남깁니다. 실패하면 부른 쪽이 이 파일의
# 끝을 읽어 오류 메시지에 넣습니다. 긴 출력 속에서 원인을 찾아 올리는 일을
# 사람에게 시키지 않기 위해서입니다.
LOG=${LOG:-/content/setup.log}
exec > >(tee "$LOG") 2>&1

# 어느 단계에서 멈췄는지 남깁니다. set -e 로 끝나면 마지막 줄이 원인과
# 멀리 떨어져 있어서, 오류만 보고는 어느 단계인지 알 수 없습니다.
trap 'echo; echo "!!! ${STEP:-준비} 단계에서 멈췄습니다 (줄 $LINENO)"' ERR

REPO_URL=https://github.com/tjdbf061106-sketch/2026_DSWU_DL
WORK=/content/2026_DSWU_DL
GNINA=/content/gnina
GNINA_URL=https://github.com/gnina/gnina/releases/download/v1.3.3/gnina.cuda12.8.static
BACKUP=${BACKUP:-/content/drive/MyDrive/jak1_docking}
CANDIDATES=${CANDIDATES:-267}
EXHAUSTIVENESS=${EXHAUSTIVENESS:-4}

STEP="저장소"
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
STEP="파이썬 꾸러미"
echo "=== 2/6  파이썬 꾸러미 ==="
pip install -q rdkit pandas
python3 -c "import rdkit, pandas; print('rdkit, pandas 준비됨')"

echo
STEP="GNINA"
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

# GNINA 는 CUDA 빌드라, GPU 를 쓰지 않을 때도 CUDA 런타임이 있어야 뜹니다.
# GPU 런타임에는 PyTorch 가 받아둔 것이 있지만 CPU 런타임에는 없을 수 있어,
# 없으면 받아서 경로를 다시 잡습니다.
if ! "$GNINA" --version > /dev/null 2>&1; then
  echo "  CUDA 라이브러리가 없습니다. 받습니다."
  pip install -q nvidia-cuda-runtime-cu12 nvidia-cublas-cu12 nvidia-cudnn-cu12                  nvidia-curand-cu12 nvidia-cusparse-cu12 nvidia-cusolver-cu12                  nvidia-cuda-nvrtc-cu12 || true
  LIBS=$(python3 - <<'PYEOF2'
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
PYEOF2
)
  export LD_LIBRARY_PATH="$LIBS:${LD_LIBRARY_PATH:-}"
fi

if "$GNINA" --version > /dev/null 2>&1; then
  "$GNINA" --version | head -1
else
  echo "  GNINA 를 실행할 수 없습니다. 없는 라이브러리:"
  ldd "$GNINA" | grep -i 'not found' || true
  echo "  LD_LIBRARY_PATH=$LD_LIBRARY_PATH"
  exit 1
fi

# GNINA 는 잘못된 입력으로 0 이 아닌 코드로 끝납니다. pipefail 이 켜져 있으면
# grep 이 찾았는지와 상관없이 파이프 전체가 실패로 읽혀, GPU 가 없는데
# 있다고 판단하게 됩니다. 출력을 먼저 받아두고 따로 봅니다.
PROBE=$("$GNINA" -r /dev/null -l /dev/null 2>&1 || true)
if echo "$PROBE" | grep -q 'No GPU detected'; then
  GPU_FLAG=""
  echo "  GPU 없음 — CPU 로 돕니다 (분자당 약 75초)"
else
  GPU_FLAG="--gpu"
  echo "  GPU 사용 (분자당 약 45~70초)"
fi

CPUS=$(nproc)
echo "  CPU ${CPUS}개"

echo
STEP="도킹 대상"
echo "=== 4/6  도킹 대상 ==="
python3 -u -I scripts/12_build_docking_set.py --novel "$CANDIDATES"
python3 -u -I scripts/05_prepare_ligands.py \
  --input experiment/docking/docking_set.csv \
  --output experiment/docking/docking_set.sdf --progress-every 25

echo
STEP="재도킹 검증"
echo "=== 5/6  재도킹 검증 ==="
# 통과하지 못하면 점수를 읽을 수 없으므로 여기서 멈춥니다.
python3 -u -I scripts/06_dock_gnina.py --validate \
  --gnina-binary "$GNINA" $GPU_FLAG \
  --cpu "$CPUS" --exhaustiveness "$EXHAUSTIVENESS"

echo
STEP="도킹"
echo "=== 6/6  도킹 ==="
python3 -u -I scripts/17_dock_in_chunks.py \
  --gnina-binary "$GNINA" $GPU_FLAG \
  --cpu "$CPUS" --exhaustiveness "$EXHAUSTIVENESS" \
  --backup "$BACKUP"
