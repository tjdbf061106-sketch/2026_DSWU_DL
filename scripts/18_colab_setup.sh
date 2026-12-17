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

# 없는 라이브러리를 읽어 필요한 꾸러미를 찾아 받고, 쓸 경로를 돌려줍니다.
# 꾸러미 이름을 손으로 적어두면 빠진 것이 하나씩 드러납니다 -- 여기서는
# cuFFT 가 그랬습니다. 짐작하지 않고 ldd 가 말하는 것만 받습니다.
if ! LIBS=$(python3 -I scripts/19_resolve_cuda_libs.py "$GNINA"); then
  echo "  GNINA 를 실행할 수 없습니다."
  exit 1
fi
export LD_LIBRARY_PATH="$LIBS:${LD_LIBRARY_PATH:-}"
"$GNINA" --version | head -1

PROBE=$("$GNINA" -r /dev/null -l /dev/null 2>&1 || true)
if echo "$PROBE" | grep -q 'No GPU detected'; then
  GPU_FLAG=""
  echo "  GPU 없음 — CPU 로 돕니다 (분자당 약 86초)"
else
  GPU_FLAG="--gpu"
  echo "  GPU 사용"
fi

# REQUIRE_GPU=1 이면 재어 봅니다. 위의 판단은 GNINA 가 하는 말을 읽은
# 것뿐이고, 장치를 잡았다고 해놓고 CPU 로 도는 경우를 걸러내지 못합니다.
# 한 분자를 GPU 와 CPU 로 각각 돌려 시간을 비교합니다. 2~3분 걸립니다.
if [ "${REQUIRE_GPU:-0}" = "1" ]; then
  echo
  STEP="GPU 확인"
  if ! python3 -u -I scripts/21_check_gpu.py \
        --gnina-binary "$GNINA" --cpu "$(nproc)"; then
    echo
    echo "  GPU 로 돌리라고 하셨는데 GPU 로 돌지 않습니다. 멈춥니다."
    echo "  CPU 로라도 돌리시려면 REQUIRE_GPU 를 빼고 다시 실행하십시오."
    exit 1
  fi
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
# 재도킹 검증 결과는 런타임이 죽으면 같이 사라집니다. 묶음만 백업하고
# 이것을 빼두어서, 어제 통과한 검증의 기록이 남지 않았습니다.
if [ -n "${BACKUP:-}" ] && [ -f experiment/docking/redock_KEV_result.json ]; then
  mkdir -p "$BACKUP"
  cp experiment/docking/redock_KEV_result.json "$BACKUP/"
  cp experiment/docking/redock_KEV_poses.sdf "$BACKUP/" 2>/dev/null || true
  echo "  재도킹 검증 결과도 백업했습니다"
fi

python3 -u -I scripts/17_dock_in_chunks.py \
  --gnina-binary "$GNINA" $GPU_FLAG \
  --cpu "$CPUS" --exhaustiveness "$EXHAUSTIVENESS" \
  --backup "$BACKUP"
