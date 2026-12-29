#!/usr/bin/env sh
set -eu

FLUTTER_SEED="${FLUTTER_SEED:-/opt/flutter-seed}"
FLUTTER_HOME="${FLUTTER_HOME:-/home/dev/flutter}"
WORKSPACE="${WORKSPACE:-/workspace}"

# flutter-sdk ボリュームが空（または未初期化）ならシードから初期化
if [ ! -x "${FLUTTER_HOME}/bin/flutter" ] && [ -d "${FLUTTER_SEED}" ]; then
  echo "Initializing Flutter SDK volume from ${FLUTTER_SEED}..."
  mkdir -p "${FLUTTER_HOME}"
  # 途中失敗時の残骸を減らすため、既存の中身を空にしてからコピー
  find "${FLUTTER_HOME}" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
  cp -a "${FLUTTER_SEED}/." "${FLUTTER_HOME}/"
fi

add_safe_dir() {
  dir="$1"
  if [ -d "${dir}" ] && ! git config --global --get-all safe.directory 2>/dev/null | grep -Fxq "${dir}"; then
    git config --global --add safe.directory "${dir}" || true
  fi
}

add_safe_dir "${WORKSPACE}"
add_safe_dir "${FLUTTER_HOME}"

exec "$@"
