#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON_FORMULA="python@3.12"

echo "=== 1. Homebrewの確認 ==="
if ! command -v brew >/dev/null 2>&1; then
    echo "Error: Homebrew が見つかりません。https://brew.sh を参照して導入してください。" >&2
    exit 1
fi
brew --version

echo ""
echo "=== 2. ${PYTHON_FORMULA} の確認 ==="
if ! brew list --versions "$PYTHON_FORMULA" >/dev/null 2>&1; then
    echo "${PYTHON_FORMULA} が見つからないためインストールします。"
    brew install "$PYTHON_FORMULA"
else
    brew list --versions "$PYTHON_FORMULA"
fi

BREW_PYTHON="$(brew --prefix "$PYTHON_FORMULA")/bin/python3.12"
if [ ! -x "$BREW_PYTHON" ]; then
    echo "Error: ${BREW_PYTHON} が見つかりません。" >&2
    exit 1
fi
echo "Using: $BREW_PYTHON ($("$BREW_PYTHON" --version))"

echo ""
echo "=== 3. 仮想環境(.venv)の作成 ==="
if [ ! -f "$SCRIPT_DIR/.venv/bin/activate" ]; then
    "$BREW_PYTHON" -m venv "$SCRIPT_DIR/.venv"
    echo ".venv を作成しました。"
else
    echo ".venv は既に存在するためスキップします。"
fi

echo ""
echo "=== 4. 仮想環境の有効化とpipの更新 ==="
source "$SCRIPT_DIR/.venv/bin/activate"
pip install --upgrade pip

echo ""
echo "=== 5. NDLOCR-Liteの導入 ==="
if [ ! -d "$SCRIPT_DIR/ndlocr-lite" ]; then
    git clone https://github.com/ndl-lab/ndlocr-lite "$SCRIPT_DIR/ndlocr-lite"
else
    echo "ndlocr-lite/ は既に存在するためcloneをスキップします。"
fi
pip install -r "$SCRIPT_DIR/ndlocr-lite/requirements.txt"

echo ""
echo "=== セットアップ完了 ==="
echo "./convert_PDF2TXT.sh と ./search_PDF.sh が利用可能です。"
