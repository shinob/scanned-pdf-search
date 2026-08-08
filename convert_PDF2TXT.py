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


class SetupError(RuntimeError):
    """`.venv` や NDLOCR-Lite が未セットアップの場合に送出する。"""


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


def _resolve_ocr_runner(device: str | None) -> tuple[Path, Path, str]:
    venv_python = resolve_venv_python()
    if venv_python is None:
        raise SetupError(".venv が見つかりません。SETUP.md を参照してセットアップしてください。")

    ndlocr_script = SCRIPT_DIR / "ndlocr-lite" / "src" / "ocr.py"
    if not ndlocr_script.is_file():
        raise SetupError(f"NDLOCR-Lite が見つかりません ({ndlocr_script})。SETUP.md を参照してセットアップしてください。")

    return venv_python, ndlocr_script, device or detect_device()


def run_ocr(source_dir: Path, target_dir: Path, device: str | None = None) -> None:
    """source_dir直下の全PDFをOCRし、target_dirに .json と _text.pdf を出力する。

    convert_PDF2TXT.sh 相当の処理本体。CLI(main)とWebアプリの両方から呼ばれる。
    """
    venv_python, ndlocr_script, resolved_device = _resolve_ocr_runner(device)

    target_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(venv_python),
            str(ndlocr_script),
            "--sourcedir", str(source_dir),
            "--output", str(target_dir),
            "--device", resolved_device,
            "--json-only",
        ],
        check=True,
    )


def run_one_ocr(pdf_path: Path, target_dir: Path, device: str | None = None) -> None:
    """pdf_path（1件のPDFファイル）のみをOCRし、target_dirに .json と _text.pdf を出力する。

    run_ocr()と異なりディレクトリ内の他のPDFには触れない。1件だけ処理したい
    Webアプリのアップロード時など、既存の出力を不要に再生成したくない場合に使う。
    """
    venv_python, ndlocr_script, resolved_device = _resolve_ocr_runner(device)

    target_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(venv_python),
            str(ndlocr_script),
            "--sourcepdf", str(pdf_path),
            "--output", str(target_dir),
            "--device", resolved_device,
            "--json-only",
        ],
        check=True,
    )


def main() -> int:
    source_root = SCRIPT_DIR / "PDF"
    target_root = SCRIPT_DIR / "PDF-ocr"
    device = detect_device()
    print(f"Using OCR device: {device}")

    for dirpath, _dirnames, filenames in os.walk(source_root):
        dir_path = Path(dirpath)
        if not any(name.endswith(".pdf") for name in filenames):
            continue

        rel_path = dir_path.relative_to(source_root)
        target_dir = target_root / rel_path

        print(f"Processing: {dir_path} -> {target_dir}")
        try:
            run_ocr(dir_path, target_dir, device)
        except SetupError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
