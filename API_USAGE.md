# API利用ガイド（AIエージェント向け）

`app.py` はブラウザ向けのHTML画面に加えて、`/api/` 配下にJSONベースのAPIエンドポイントを提供する。AIエージェント等、プログラムから直接この仕組みを操作したい場合はこちらを使う。

内部処理は既存のHTML画面（`/`, `/date/<date>`, `/upload`, `/search`, `/pdf/<date>/<filename>`）と共通で、`convert_PDF2TXT.py` の `run_one_ocr()` と `search_PDF.py` の `iter_matches()` をそのまま再利用している。挙動の差異はレスポンス形式（HTML/リダイレクトかJSONか）のみ。

## 起動方法

```bash
source .venv/bin/activate        # Mac/Linux（Windowsは .venv\Scripts\activate）
pip install -r requirements.txt  # 初回のみ
python app.py
```

`http://127.0.0.1:8000` （localhost限定）で待ち受ける。ベースURLは以降すべて `http://127.0.0.1:8000` を想定。

起動時に環境変数で調整できるオプション:

| 環境変数 | 既定値 | 説明 |
|---|---|---|
| `FLASK_DEBUG` | 無効 | `1`/`true`/`yes` でWerkzeugデバッガ・自動リロードを有効化 |
| `MAX_UPLOAD_MB` | `10` | `POST /api/upload` / `POST /upload` の1リクエストあたりの最大サイズ（MB） |

## 共通仕様

- レスポンスはすべて `application/json`（UTF-8、日本語はエスケープせずそのまま返す）。ただし `GET /api/pdf/<date>/<filename>` のみ `application/pdf` を返す。
- 日付は `YYYY-MM-DD` 形式のみ受け付ける（例: `2026-08-08`）。不正な形式は `400` を返す。
- エラー時は `{"error": "メッセージ"}` を返す。ステータスコードはエラー内容に応じて `400` / `404` / `413` / `500`。
- アップロードリクエストが `MAX_UPLOAD_MB` を超えると、ファイルは一切保存されずに `413` が返る（`{"error": "アップロードサイズが上限（10MB）を超えています。"}`）。
- 認証機構はない。localhost限定運用が前提のため、外部公開する場合は別途認証を追加すること。

---

## GET /api/dates

登録済みの日付フォルダ一覧を返す。`year` / `month` クエリで絞り込み可能。

**クエリパラメータ**

| 名前 | 必須 | 説明 |
|---|---|---|
| `year` | 任意 | `YYYY` 形式で年を絞り込み |
| `month` | 任意 | `MM` 形式で月を絞り込み |

**例**

```bash
curl "http://127.0.0.1:8000/api/dates"
curl "http://127.0.0.1:8000/api/dates?year=2026&month=08"
```

**レスポンス例**

```json
{
  "dates": ["2026-08-08", "2026-08-03", "2026-08-02"],
  "years": ["2026"],
  "months": ["01", "02", ..., "12"]
}
```

---

## GET /api/dates/<date>/pdfs

指定日付フォルダ配下のPDF一覧を、OCR状況込みで返す。

**例**

```bash
curl "http://127.0.0.1:8000/api/dates/2026-08-08/pdfs"
```

**レスポンス例**

```json
{
  "date": "2026-08-08",
  "pdfs": [
    {
      "name": "2026-08-07_サンプル店_お知らせ.pdf",
      "ocr_done": true,
      "view_name": "2026-08-07_サンプル店_お知らせ_text.pdf"
    }
  ]
}
```

- `ocr_done`: OCR済み（`_text.pdf` が存在する）かどうか。
- `view_name`: `GET /api/pdf/<date>/<filename>` に渡すべきファイル名（OCR済みならテキストレイヤー入りPDFの名前、未OCRなら元PDFの名前）。

**エラー**: 日付形式が不正なら `400`。

---

## POST /api/upload

PDFをアップロードし、その場でOCR（`convert_PDF2TXT.run_one_ocr()`、アップロードした各ファイルに対して個別に実行）を実行する。`multipart/form-data` で送信する。

**フォームフィールド**

| 名前 | 必須 | 説明 |
|---|---|---|
| `date` | 必須 | `YYYY-MM-DD` 形式 |
| `files` | 必須 | PDFファイル（複数可、`.pdf` 以外は無視される） |

**例**

```bash
curl -X POST "http://127.0.0.1:8000/api/upload" \
  -F "date=2026-08-08" \
  -F "files=@/path/to/scan1.PDF" \
  -F "files=@/path/to/Scan2.pdf"
```

保存されるファイル名は小文字化される（`scan1.PDF` → `scan1.pdf`、`Scan2.pdf` → `scan2.pdf`）。`saved` には小文字化後の実際のファイル名が入るため、`GET /api/dates/<date>/pdfs` 等で後から参照する際はこの値を使うこと。

OCRはアップロードしたファイルごとに個別実行され、結果は `ocr_results` にファイル単位で入る（`saved` と同じ順序とは限らないため、`name` で対応付けること）。

**レスポンス例（全件成功、ステータスコード `200`）**

```json
{
  "date": "2026-08-08",
  "saved": ["scan1.pdf", "scan2.pdf"],
  "ocr_status": "done",
  "ocr_results": [
    {"name": "scan1.pdf", "status": "done"},
    {"name": "scan2.pdf", "status": "done"}
  ]
}
```

**レスポンス例（一部のみ失敗、ステータスコード `207`）**

```json
{
  "date": "2026-08-08",
  "saved": ["scan1.pdf", "scan2.pdf"],
  "ocr_status": "partial",
  "ocr_results": [
    {"name": "scan1.pdf", "status": "done"},
    {"name": "scan2.pdf", "status": "error", "error": "OCR実行中にエラーが発生しました: ..."}
  ]
}
```

**レスポンス例（全件失敗、`.venv`やNDLOCR-Lite未セットアップ等、ステータスコード `500`）**

```json
{
  "date": "2026-08-08",
  "saved": ["scan1.pdf", "scan2.pdf"],
  "ocr_status": "error",
  "ocr_results": [
    {"name": "scan1.pdf", "status": "error", "error": "OCRエラー: .venv が見つかりません。SETUP.md を参照してセットアップしてください。"},
    {"name": "scan2.pdf", "status": "error", "error": "OCRエラー: .venv が見つかりません。SETUP.md を参照してセットアップしてください。"}
  ]
}
```
ファイル自体の保存は失敗の有無に関わらず成功しているため、`saved` には常に保存済み全ファイル名が入る。`.venv`未セットアップ等、環境起因のエラー（`SetupError`）は1件目で検出した時点でそれ以降のファイルは実行せずまとめてエラー扱いにする（同じエラーが繰り返されるだけのため）。

**注意**:
- OCR処理は同期実行のため、PDF枚数によっては応答に時間がかかる（タイムアウトを長めに設定すること）。
- OCRは `convert_PDF2TXT.run_one_ocr()` により**今回アップロードしたファイルのみ**を対象に実行される。同日フォルダに既存のPDFがあっても、それらは再OCRされない（`PDF-ocr/<date>/` 内の既存の `.json` / `_text.pdf` は変更されない）。
- `ocr_status` は `done`（全件成功）/ `partial`（一部成功、HTTP `207`）/ `error`（全件失敗、HTTP `500`）のいずれか。

**エラー**: `date` が不正/未指定、`files` が空、`.pdf` が1件も無い場合は `400`。

---

## GET /api/search

OCR済みテキスト（`PDF-ocr/` 配下の `.json`）に対してAND検索する。

**クエリパラメータ**

| 名前 | 必須 | 説明 |
|---|---|---|
| `q` | 必須 | 検索キーワード（空白区切りで複数指定するとAND検索） |
| `date` | 任意 | `YYYY-MM-DD` 形式で対象日付を絞り込み |

**例**

```bash
curl -G "http://127.0.0.1:8000/api/search" --data-urlencode "q=お知らせ"
curl -G "http://127.0.0.1:8000/api/search" --data-urlencode "q=お知らせ 案内" --data-urlencode "date=2026-08-08"
```

**レスポンス例**

```json
{
  "query": "お知らせ",
  "date": "",
  "results": [
    {
      "date": "2026-08-08",
      "name": "2026-08-07_サンプル店_お知らせ_text.pdf",
      "ocr_done": true,
      "count": 7
    }
  ]
}
```

- `count`: そのファイル内でキーワードにマッチした行数（同一ファイル内の複数ヒットは1件に集約されている）。
- `name`: OCR済みなら `_text.pdf` のファイル名。`GET /api/pdf/<date>/<filename>` にそのまま渡せる。

**エラー**: `q` 未指定、または `date` の形式が不正なら `400`。

---

## GET /api/pdf/<date>/<filename>

PDF本体（`application/pdf`）を返す。`PDF-ocr/<date>/` を優先し、無ければ `PDF/<date>/` から探す。

**例**

```bash
curl -o result.pdf "http://127.0.0.1:8000/api/pdf/2026-08-08/2026-08-07_%E3%82%B5%E3%83%B3%E3%83%97%E3%83%AB%E5%BA%97_%E3%81%8A%E7%9F%A5%E3%82%89%E3%81%9B_text.pdf"
```

ファイル名は日本語を含むためURLエンコードすること（`curl -G --data-urlencode` は使えないパス埋め込みのため、事前にパーセントエンコードするか、URLライブラリに任せる）。

**エラー**: 日付形式が不正なら `400`、該当PDFが存在しなければ `404`。

---

## AIエージェントからの典型的な利用フロー

1. `GET /api/dates` で存在する日付一覧を把握する。
2. `POST /api/upload` で新規PDFを投入し、OCRを実行する。
3. `GET /api/search?q=...` でキーワード検索し、ヒットしたファイルの `date` / `name` を得る。
4. `GET /api/pdf/<date>/<name>` でPDF本体を取得する。

## HTML版との対応表

| API | 対応するHTML画面/処理 |
|---|---|
| `GET /api/dates` | `GET /` |
| `GET /api/dates/<date>/pdfs` | `GET /date/<date>` |
| `POST /api/upload` | `POST /upload` |
| `GET /api/search` | `GET /search` |
| `GET /api/pdf/<date>/<filename>` | `GET /pdf/<date>/<filename>` |
