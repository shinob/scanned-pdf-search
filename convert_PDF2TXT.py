#!/usr/bin/env python3
"""convert_PDF2TXT.sh のPython版（Windows等、Bashが無い環境向け）。"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def resolve_venv_python() -> Path | None:
    candidates = [
        SCRIPT_DIR / ".venv" / "bin" / "python",
        SCRIPT_DIR / ".venv" / "Scripts" / "python.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def detect_device() -> str:
    override = os.environ.get("OCR_DEVICE")
    if override:
        return override
    if platform.system() != "Darwin" and shutil.which("nvidia-smi"):
        return "cuda"
    return "cpu"


def main() -> int:
    venv_python = resolve_venv_python()
    if venv_python is None:
        print("Error: .venv が見つかりません。SETUP.md を参照してセットアップしてください。", file=sys.stderr)
        return 1

    source_dir = SCRIPT_DIR / "PDF"
    target_base = SCRIPT_DIR / "PDF-ocr"

    device = detect_device()
    print(f"Using OCR device: {device}")

    ndlocr_script = SCRIPT_DIR / "ndlocr-lite" / "src" / "ocr.py"
    if not ndlocr_script.is_file():
        print(
            f"Error: NDLOCR-Lite が見つかりません ({ndlocr_script})。SETUP.md を参照してセットアップしてください。",
            file=sys.stderr,
        )
        return 1

    for dirpath, _dirnames, filenames in os.walk(source_dir):
        dir_path = Path(dirpath)
        if not any(name.endswith(".pdf") for name in filenames):
            continue

        rel_path = dir_path.relative_to(source_dir)
        target_dir = target_base / rel_path
        target_dir.mkdir(parents=True, exist_ok=True)

        print(f"Processing: {dir_path} -> {target_dir}")
        subprocess.run(
            [
                str(venv_python),
                str(ndlocr_script),
                "--sourcedir", str(dir_path),
                "--output", str(target_dir),
                "--device", device,
                "--json-only",
            ],
            check=True,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
