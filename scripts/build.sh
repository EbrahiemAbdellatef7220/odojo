#!/usr/bin/env bash
# Builds dist/Odojo-Setup.exe and dist/odojo-linux.tar.gz.
# Needs: makensis (sudo apt install nsis), python3 with pip, unzip, tar.
set -e
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
mkdir -p dist build

# uv for Windows is bundled into the installer; it comes from the official PyPI wheel.
if [ ! -f installer/uv.exe ]; then
  python3 -m pip download uv --platform win_amd64 --only-binary=:all: --no-deps -q -d build/uv
  (cd build/uv && unzip -o -q uv-*.whl)
  cp "$(find build/uv -name uv.exe | head -1)" installer/uv.exe
fi

(cd installer && makensis -V2 odojo.nsi)
mv installer/Odojo-Setup.exe dist/

rm -rf build/odojo
mkdir -p build/odojo
cp -r devkit start.sh install-linux.sh README.md LICENSE build/odojo/
find build/odojo -name __pycache__ -prune -exec rm -rf {} +
tar -C build -czf dist/odojo-linux.tar.gz odojo

(cd dist && sha256sum Odojo-Setup.exe odojo-linux.tar.gz > SHA256SUMS.txt)
ls -la dist
echo "To publish: copy dist/Odojo-Setup.exe, dist/odojo-linux.tar.gz and dist/SHA256SUMS.txt into downloads/ and commit."
