#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ ! -f "$SCRIPT_DIR/.venv/bin/activate" ]; then
    echo "Error: .venv が見つかりません。SETUP.md を参照してセットアップしてください。" >&2
    exit 1
fi
source "$SCRIPT_DIR/.venv/bin/activate"

SOURCE_DIR="$SCRIPT_DIR/PDF"
TARGET_BASE="$SCRIPT_DIR/PDF-ocr"

# OCR実行デバイスを自動判定する（Linux+NVIDIA: cuda / それ以外: cpu）
# NDLOCR-Liteは cpu / cuda のみ対応（mpsは未対応）
# 呼び出し時に OCR_DEVICE を指定すれば上書きできる（例: OCR_DEVICE=cuda ./convert_PDF2TXT.sh）
detect_device() {
    if [ "$(uname)" != "Darwin" ] && command -v nvidia-smi >/dev/null 2>&1; then
        echo "cuda"
    else
        echo "cpu"
    fi
}
DEVICE="${OCR_DEVICE:-$(detect_device)}"
echo "Using OCR device: $DEVICE"

NDLOCR_SCRIPT="$SCRIPT_DIR/ndlocr-lite/src/ocr.py"
if [ ! -f "$NDLOCR_SCRIPT" ]; then
    echo "Error: NDLOCR-Lite が見つかりません ($NDLOCR_SCRIPT)。SETUP.md を参照してセットアップしてください。" >&2
    exit 1
fi

# orderディレクトリ内の各フォルダを走査し、pdfが含まれる場合にOCR処理を実行する
find "$SOURCE_DIR" -type d | while read -r dir; do
    # ディレクトリ内にPDFが存在するか確認
    if ls "$dir"/*.pdf >/dev/null 2>&1; then
        # 相対パスを計算してターゲット先のディレクトリを特定
        rel_path="${dir#$SOURCE_DIR/}"
        target_dir="$TARGET_BASE/$rel_path"

        # 出力先ディレクトリの作成（既存の場合はそのまま）
        mkdir -p "$target_dir"

        echo "Processing: $dir -> $target_dir"
        python3 "$NDLOCR_SCRIPT" \
          --sourcedir "$dir" \
          --output "$target_dir" \
          --device "$DEVICE" \
          --json-only
    fi
done
