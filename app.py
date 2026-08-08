#!/usr/bin/env python3
"""PDFアップロード・OCR・検索を行うFlask Webアプリ（localhost限定を想定）。

convert_PDF2TXT.py の run_one_ocr() と search_PDF.py の iter_matches() を
そのまま流用しており、CLIと同じロジックでOCR・検索を行う。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_from_directory, url_for

import convert_PDF2TXT
import search_PDF

BASE_DIR = Path(__file__).resolve().parent
PDF_DIR = BASE_DIR / "PDF"
PDF_OCR_DIR = BASE_DIR / "PDF-ocr"

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')

DEFAULT_MAX_UPLOAD_MB = 10

app = Flask(__name__)
app.secret_key = os.urandom(24)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_UPLOAD_MB", DEFAULT_MAX_UPLOAD_MB)) * 1024 * 1024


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

    saved: list[str] = []
    for f in files:
        filename = safe_filename(f.filename).lower()
        if not filename.endswith(".pdf"):
            continue
        f.save(date_dir / filename)
        saved.append(filename)

    if not saved:
        flash("PDFファイルが見つかりませんでした（.pdfのみ対応）。")
        return redirect(url_for("show_date", date=date))

    target_dir = PDF_OCR_DIR / date
    failed: list[str] = []
    setup_error: convert_PDF2TXT.SetupError | None = None
    for filename in saved:
        if setup_error is not None:
            failed.append(filename)
            continue
        try:
            convert_PDF2TXT.run_one_ocr(date_dir / filename, target_dir)
        except convert_PDF2TXT.SetupError as exc:
            setup_error = exc
            failed.append(filename)
        except Exception:  # noqa: BLE001 - OCR失敗を画面に表示するため広く捕捉
            failed.append(filename)

    if setup_error is not None:
        flash(f"OCRエラー: {setup_error}")
    elif failed:
        flash(f"{len(saved) - len(failed)}/{len(saved)}件のPDFをOCRしました（失敗: {', '.join(failed)}）。")
    else:
        flash(f"{len(saved)}件のPDFをOCRしました。")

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


@app.route("/api/dates")
def api_dates():
    """日付一覧を返す。year/monthクエリパラメータで絞り込み可能。"""
    dates = list_dates()

    year = request.args.get("year", "").strip()
    month = request.args.get("month", "").strip()

    filtered = dates
    if year:
        filtered = [d for d in filtered if d[:4] == year]
    if month:
        filtered = [d for d in filtered if d[5:7] == month]

    return jsonify({
        "dates": filtered,
        "years": available_years(dates),
        "months": [f"{m:02d}" for m in range(1, 13)],
    })


@app.route("/api/dates/<date>/pdfs")
def api_pdfs_for_date(date: str):
    """指定日付フォルダ配下のPDF一覧（OCR状況込み）を返す。"""
    if not is_valid_date(date):
        return jsonify({"error": "日付はYYYY-MM-DD形式で指定してください。"}), 400
    return jsonify({"date": date, "pdfs": list_pdfs_for_date(date)})


@app.route("/api/upload", methods=["POST"])
def api_upload():
    """PDFをアップロードしてOCRを実行する。multipart/form-data: date, files[]。"""
    date = request.form.get("date", "").strip()
    if not is_valid_date(date):
        return jsonify({"error": "日付はYYYY-MM-DD形式で指定してください。"}), 400

    files = [f for f in request.files.getlist("files") if f.filename]
    if not files:
        return jsonify({"error": "ファイルが選択されていません。"}), 400

    date_dir = PDF_DIR / date
    date_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []
    for f in files:
        filename = safe_filename(f.filename).lower()
        if not filename.endswith(".pdf"):
            continue
        f.save(date_dir / filename)
        saved_files.append(filename)

    if not saved_files:
        return jsonify({"error": "PDFファイルが見つかりませんでした（.pdfのみ対応）。"}), 400

    target_dir = PDF_OCR_DIR / date
    ocr_results: list[dict] = []
    setup_error: convert_PDF2TXT.SetupError | None = None
    for filename in saved_files:
        if setup_error is not None:
            ocr_results.append({
                "name": filename,
                "status": "error",
                "error": f"OCRエラー: {setup_error}",
            })
            continue
        try:
            convert_PDF2TXT.run_one_ocr(date_dir / filename, target_dir)
            ocr_results.append({"name": filename, "status": "done"})
        except convert_PDF2TXT.SetupError as exc:
            setup_error = exc
            ocr_results.append({"name": filename, "status": "error", "error": f"OCRエラー: {exc}"})
        except Exception as exc:  # noqa: BLE001 - OCR失敗をレスポンスに含めるため広く捕捉
            ocr_results.append({
                "name": filename,
                "status": "error",
                "error": f"OCR実行中にエラーが発生しました: {exc}",
            })

    statuses = {r["status"] for r in ocr_results}
    if statuses == {"done"}:
        overall_status, status_code = "done", 200
    elif statuses == {"error"}:
        overall_status, status_code = "error", 500
    else:
        overall_status, status_code = "partial", 207

    return jsonify({
        "date": date,
        "saved": saved_files,
        "ocr_status": overall_status,
        "ocr_results": ocr_results,
    }), status_code


@app.route("/api/search")
def api_search():
    """OCR済みテキストを対象にAND検索する。クエリパラメータ: q（必須）, date（任意）。"""
    query = request.args.get("q", "").strip()
    date_filter = request.args.get("date", "").strip()
    if date_filter and not is_valid_date(date_filter):
        return jsonify({"error": "日付はYYYY-MM-DD形式で指定してください。"}), 400
    if not query:
        return jsonify({"error": "検索キーワード(q)を指定してください。"}), 400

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
            hit_date = rel.parts[0] if len(rel.parts) > 1 else ""
        except ValueError:
            hit_date = ""
        seen[key] = {
            "date": hit_date,
            "name": text_pdf.name if text_pdf.is_file() else file_path.name,
            "ocr_done": text_pdf.is_file(),
            "count": 1,
        }
    return jsonify({"query": query, "date": date_filter, "results": list(seen.values())})


@app.route("/api/pdf/<date>/<filename>")
def api_view_pdf(date: str, filename: str):
    """PDFファイル本体（application/pdf）を返す。"""
    if not is_valid_date(date):
        return jsonify({"error": "日付はYYYY-MM-DD形式で指定してください。"}), 400
    filename = safe_filename(filename)
    for directory in (PDF_OCR_DIR / date, PDF_DIR / date):
        file_path = directory / filename
        if file_path.is_file() and file_path.suffix.lower() == ".pdf":
            return send_from_directory(directory, filename, mimetype="application/pdf")
    return jsonify({"error": "指定されたPDFが見つかりません。"}), 404


@app.errorhandler(413)
def handle_too_large(_exc):
    max_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
    message = f"アップロードサイズが上限（{max_mb}MB）を超えています。"
    if request.path.startswith("/api/"):
        return jsonify({"error": message}), 413
    flash(message)
    return redirect(request.referrer or url_for("index"))


if __name__ == "__main__":
    # macOSはポート5000をAirPlay Receiverが使うことが多いため8000を使用
    # デバッグモード（Werkzeugデバッガ等）は既定で無効。有効にする場合は
    # FLASK_DEBUG=1 python app.py のように環境変数で指定する。
    debug = os.environ.get("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=8000, debug=debug)
