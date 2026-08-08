#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 検索対象のルートディレクトリ
SEARCH_DIR="$SCRIPT_DIR/PDF-ocr"

# 引数のチェック
if [ -z "$1" ]; then
    echo "使用法: $0 <検索したい文字>"
    exit 1
fi

SEARCH_TERM="$1"

# OSに応じてPDFを開くコマンドを切り替える
open_pdf() {
    case "$(uname)" in
        Darwin) open "$1" ;;
        Linux)  command -v xdg-open >/dev/null 2>&1 && xdg-open "$1" >/dev/null 2>&1 || echo "Warning: xdg-open not found" ;;
        *)      echo "Warning: unsupported OS, please open manually: $1" ;;
    esac
}

echo "Searching for: '$SEARCH_TERM' in $SEARCH_DIR"
echo "--------------------------------------------------"

# grepを実行し、ヒットした内容を一行ずつ処理する（テキストレイヤーPDFは検索対象から除外）
grep -rin --exclude="*_text.pdf" "$SEARCH_TERM" "$SEARCH_DIR" | while IFS=: read -r file line content; do
    if [ -z "$file" ]; then continue; fi

    echo "Match found in: $file (Line $line)"

    # NDLOCR-Liteはヒットしたファイル（.json）と同じディレクトリ・同じstemで
    # テキストレイヤー入りPDF（{stem}_text.pdf）を生成しているため、それを直接開く。
    file_dir=$(dirname "$file")
    stem=$(basename "$file")
    stem="${stem%.*}"
    target_pdf="${file_dir}/${stem}_text.pdf"

    if [ -f "$target_pdf" ]; then
        echo "Opening PDF: $target_pdf"
        open_pdf "$target_pdf"
    else
        echo "Warning: No text-layer PDF found for $file (Expected: $target_pdf)"
    fi
    echo "--------------------------------------------------"
done
