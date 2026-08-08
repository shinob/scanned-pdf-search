#!/usr/bin/env python3
"""PDFアップロード・OCR・検索を行うFlask Webアプリ（localhost限定を想定）。

convert_PDF2TXT.py の run_ocr() と search_PDF.py の iter_matches() を
そのまま流用しており、CLIと同じロジックでOCR・検索を行う。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, url_for

import convert_PDF2TXT
import search_PDF

BASE_DIR = Path(__file__).resolve().parent
PDF_DIR = BASE_DIR / "PDF"
PDF_OCR_DIR = BASE_DIR / "PDF-ocr"

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')

app = Flask(__name__)
app.secret_key = os.urandom(24)


def is_valid_date(date: str) -> bool:
    return bool(_DATE_RE.match(date))


def safe_filename(name: str) -> str:
    """パス区切り文字やOSで使えない文字だけを除去する（日本語ファイル名は保持する）。

    werkzeugのsecure_filename()は非ASCII文字を削除してしまうため使用しない。
    """
    name = Path(name).name
    name = _UNSAFE_CHARS.sub("_", name)
    name = name.strip(". ")
    return name or "upload.pdf"


def list_dates() -> list[str]:
    if not PDF_DIR.is_dir():
        return []
    return sorted(
        (p.name for p in PDF_DIR.iterdir() if p.is_dir()),
        reverse=True,
    )


def available_years(dates: list[str]) -> list[str]:
    return sorted({d[:4] for d in dates}, reverse=True)


def list_pdfs_for_date(date: str) -> list[dict]:
    date_dir = PDF_DIR / date
    if not date_dir.is_dir():
        return []
    items = []
    for pdf_path in sorted(date_dir.glob("*.pdf")):
        text_pdf = PDF_OCR_DIR / date / f"{pdf_path.stem}_text.pdf"
        items.append({
            "name": pdf_path.name,
            "ocr_done": text_pdf.is_file(),
            "view_name": text_pdf.name if text_pdf.is_file() else pdf_path.name,
        })
    return items


@app.route("/")
def index():
    dates = list_dates()

    year = request.args.get("year", "").strip()
    month = request.args.get("month", "").strip()

    filtered = dates
    if year:
        filtered = [d for d in filtered if d[:4] == year]
    if month:
        filtered = [d for d in filtered if d[5:7] == month]

    return render_template(
        "index.html",
        dates=filtered,
        years=available_years(dates),
        months=[f"{m:02d}" for m in range(1, 13)],
        selected_year=year,
        selected_month=month,
    )


@app.route("/date/<date>")
def show_date(date: str):
    if not is_valid_date(date):
        abort(404)
    return render_template("date.html", date=date, pdfs=list_pdfs_for_date(date))


@app.route("/upload", methods=["POST"])
def upload():
    date = request.form.get("date", "").strip()
    if not is_valid_date(date):
        flash("日付はYYYY-MM-DD形式で指定してください。")
        return redirect(request.referrer or url_for("index"))

    files = [f for f in request.files.getlist("files") if f.filename]
    if not files:
        flash("ファイルが選択されていません。")
        return redirect(url_for("show_date", date=date))

    date_dir = PDF_DIR / date
    date_dir.mkdir(parents=True, exist_ok=True)

    saved = 0
    for f in files:
        filename = safe_filename(f.filename)
        if not filename.lower().endswith(".pdf"):
            continue
        f.save(date_dir / filename)
        saved += 1

    if saved == 0:
        flash("PDFファイルが見つかりませんでした（.pdfのみ対応）。")
        return redirect(url_for("show_date", date=date))

    target_dir = PDF_OCR_DIR / date
    try:
        convert_PDF2TXT.run_ocr(date_dir, target_dir)
        flash(f"{saved}件のPDFをOCRしました。")
    except convert_PDF2TXT.SetupError as exc:
        flash(f"OCRエラー: {exc}")
    except Exception as exc:  # noqa: BLE001 - OCR失敗を画面に表示するため広く捕捉
        flash(f"OCR実行中にエラーが発生しました: {exc}")

    return redirect(url_for("show_date", date=date))


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    date_filter = request.args.get("date", "").strip()
    if date_filter and not is_valid_date(date_filter):
        flash("日付はYYYY-MM-DD形式で指定してください。")
        date_filter = ""

    results: list[dict] = []
    if query:
        search_root = (PDF_OCR_DIR / date_filter) if date_filter else None
        seen: dict[str, dict] = {}
        for file_path, _line_no in search_PDF.iter_matches(query, search_root):
            key = str(file_path)
            if key in seen:
                seen[key]["count"] += 1
                continue
            text_pdf = file_path.parent / f"{file_path.stem}_text.pdf"
            try:
                rel = file_path.relative_to(PDF_OCR_DIR)
                date = rel.parts[0] if len(rel.parts) > 1 else ""
            except ValueError:
                date = ""
            seen[key] = {
                "date": date,
                "name": text_pdf.name if text_pdf.is_file() else file_path.name,
                "ocr_done": text_pdf.is_file(),
                "count": 1,
            }
        results = list(seen.values())
    return render_template("search.html", query=query, date=date_filter, results=results)


@app.route("/pdf/<date>/<filename>")
def view_pdf(date: str, filename: str):
    if not is_valid_date(date):
        abort(404)
    filename = safe_filename(filename)
    for directory in (PDF_OCR_DIR / date, PDF_DIR / date):
        file_path = directory / filename
        if file_path.is_file() and file_path.suffix.lower() == ".pdf":
            return send_from_directory(directory, filename, mimetype="application/pdf")
    abort(404)


if __name__ == "__main__":
    # macOSはポート5000をAirPlay Receiverが使うことが多いため8000を使用
    app.run(host="127.0.0.1", port=8000, debug=True)
