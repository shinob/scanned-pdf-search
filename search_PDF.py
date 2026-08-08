#!/usr/bin/env python3
"""search_PDF.sh のPython版（Windows等、Bashが無い環境向け）。"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SEARCH_DIR = SCRIPT_DIR / "PDF-ocr"

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def open_pdf(path: Path) -> None:
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", str(path)])
    elif system == "Linux":
        if shutil.which("xdg-open"):
            subprocess.run(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            print("Warning: xdg-open not found")
    elif system == "Windows":
        os.startfile(str(path))  # type: ignore[attr-defined]
    else:
        print(f"Warning: unsupported OS, please open manually: {path}")


def iter_matches(search_term: str, root_dir: Path | None = None):
    """root_dir配下（省略時はSEARCH_DIR全体）を検索する。日付フォルダ等で絞り込みたい場合はroot_dirを指定する。

    search_termを空白区切りで複数キーワードに分割し、全キーワードがファイル内の
    どこか（行をまたいでも可）に含まれる場合にマッチとする（AND検索）。
    マッチしたファイルについては、いずれかのキーワードを含む行を1件ずつ返す。
    """
    keywords = search_term.lower().split()
    search_root = root_dir if root_dir is not None else SEARCH_DIR
    for dirpath, _dirnames, filenames in os.walk(search_root):
        for name in filenames:
            if name.endswith("_text.pdf"):
                continue
            file_path = Path(dirpath) / name
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.readlines()
            except OSError:
                continue
            content_lower = "".join(lines).lower()
            if not all(keyword in content_lower for keyword in keywords):
                continue
            for line_no, line in enumerate(lines, start=1):
                line_lower = line.lower()
                if any(keyword in line_lower for keyword in keywords):
                    yield file_path, line_no


def main() -> int:
    if len(sys.argv) < 2:
        print(f"使用法: {sys.argv[0]} <検索したい文字（空白区切りでAND検索）> [日付(YYYY-MM-DD)]")
        return 1

    search_term = sys.argv[1]
    date_filter = sys.argv[2] if len(sys.argv) > 2 else None

    search_root = SEARCH_DIR
    if date_filter:
        if not _DATE_RE.match(date_filter):
            print("Error: 日付はYYYY-MM-DD形式で指定してください。", file=sys.stderr)
            return 1
        search_root = SEARCH_DIR / date_filter

    print(f"Searching for: '{search_term}' in {search_root}")
    print("-" * 50)

    for file_path, line_no in iter_matches(search_term, search_root):
        print(f"Match found in: {file_path} (Line {line_no})")

        stem = file_path.stem
        target_pdf = file_path.parent / f"{stem}_text.pdf"

        if target_pdf.is_file():
            print(f"Opening PDF: {target_pdf}")
            open_pdf(target_pdf)
        else:
            print(f"Warning: No text-layer PDF found for {file_path} (Expected: {target_pdf})")
        print("-" * 50)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
