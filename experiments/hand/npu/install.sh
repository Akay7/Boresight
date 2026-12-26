#!/usr/bin/env bash
# Installs AMD's Ryzen AI runtime for boresight-hand --npu DIR.
#
#   npu/install.sh --accept-amd-licence DIR
#
# DIR needs about 45 GB while installing, and 27 GB after. Nothing is installed on the system:
# the runtime goes into DIR, and a small Podman image runs it. The flag means
# you have read and accept AMD's licence:
#   https://ryzenai.docs.amd.com/en/latest/licenses.html
set -euo pipefail

VERSION=1.9.0
BASE=https://download.amd.com/opendownload/RyzenAI/$VERSION
IMAGE=localhost/boresight-hand-npu:$VERSION

if [ $# -ne 2 ] || [ "$1" != --accept-amd-licence ]; then
  sed -n '2,/^set/p' "$0" | sed '$d; s/^# \{0,1\}//'
  exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$2"
dir=$(cd "$2" && pwd)
work=$dir/download
mkdir -p "$work/image"

echo "== AMD's packages"
curl -fL -C - "$BASE/RAI_1.9_Linux_NPU_XRT.zip" -o "$work/xrt.zip" || [ -s "$work/xrt.zip" ]
curl -fL -C - "$BASE/ryzen-ai-runtime_$VERSION-1_amd64.deb" -o "$work/runtime.deb" ||
  [ -s "$work/runtime.deb" ]
curl -fL "$BASE/setup_ryzen_ai.sh" -o "$work/setup_ryzen_ai.sh"
python3 "$here/fetch_wheels.py" "$VERSION" "$work/wheels"

echo "== the image"
python3 - "$work/xrt.zip" "$work/image" <<'PY'
import pathlib, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as archive:
    for name in archive.namelist():
        if name.endswith(".deb"):
            target = pathlib.Path(sys.argv[2], pathlib.PurePosixPath(name).name)
            target.write_bytes(archive.read(name))
PY
cp "$here/Containerfile" "$work/image/"
podman build -t "$IMAGE" "$work/image"

echo "== the runtime"
# AMD's script takes the newest uv, and 0.14 refuses one of AMD's wheels for
# a command named aie_clang++.
echo "uv==0.13.0" > "$work/constraints.txt"
# At /ryzen-ai here and when it runs: its files hold absolute paths.
podman run --rm --security-opt label=disable -v "$dir:/ryzen-ai" \
  -e UV_CACHE_DIR=/ryzen-ai/download/uv -e PIP_CACHE_DIR=/ryzen-ai/download/pip \
  -e PIP_CONSTRAINT=/ryzen-ai/download/constraints.txt \
  "$IMAGE" bash /ryzen-ai/download/setup_ryzen_ai.sh -a yes -y \
  -d /ryzen-ai/download/runtime.deb -c /ryzen-ai/runtime -p /ryzen-ai/venv \
  -w /ryzen-ai/download/wheels

rm -rf "$work"
echo "Done. Try: uv run boresight-hand --npu $dir"
