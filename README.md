# PDFSearch

紙をスキャンして作成したPDFを `PDF/` フォルダに日付ごとに保存し、[NDLOCR-Lite](https://github.com/ndl-lab/ndlocr-lite) でテキスト化・検索可能PDF化することで、内容を検索してPDFを表示する仕組み。

## ディレクトリ構成

`PDF/` と `PDF-ocr/` は常にこのスクリプト群と同じ階層に置く前提（パスはスクリプトの場所からの相対パスで自動解決される）。

```
PDFSearch/
├── setup.sh               # 環境構築の自動化スクリプト（Mac/Linux）
├── convert_PDF2TXT.sh     # OCR実行（Mac/Linux、Bash）
├── search_PDF.sh          # 検索（Mac/Linux、Bash）
├── convert_PDF2TXT.py     # OCR実行（Windows含む全OS、Python版。app.pyからも再利用）
├── search_PDF.py          # 検索（Windows含む全OS、Python版。app.pyからも再利用）
├── app.py                 # WebアプリのFlask本体（localhost限定）
├── templates/              # Webアプリ用HTMLテンプレート
├── requirements.txt        # Webアプリの依存関係（Flask）
├── SETUP.md              # 環境構築手順（Python仮想環境・NDLOCR-Lite導入）
├── API_USAGE.md           # /api/ 配下のJSON API利用ガイド（AIエージェント向け）
├── ndlocr-lite/           # OCRエンジン本体（gitignore対象、SETUP.mdの手順でclone）
├── .venv/                 # Python仮想環境（gitignore対象）
├── PDF/
│   └── <日付フォルダ>/
│       └── *.pdf           # スキャンした元PDF
└── PDF-ocr/
    └── <日付フォルダ>/     # convert_PDF2TXT.sh が PDF/ と同じ相対構造で出力
        ├── *.json           # 検索対象のOCR結果テキスト
        └── *_text.pdf       # 検索可能なテキストレイヤー入りPDF（search_PDF.shが開く）
```

`PDF/` と `PDF-ocr/` はスキャン文書（機密情報を含みうる）のため `.gitignore` で管理対象外にしている。

## 対応OS

- **Mac / Linux**: `setup.sh` / `convert_PDF2TXT.sh` / `search_PDF.sh`（Bash）を使用
- **Windows**: `convert_PDF2TXT.py` / `search_PDF.py`（Python版、同じ動作）を使用。環境構築は手動（[SETUP.md](./SETUP.md) のWindows向け手順を参照）
- **Webアプリ（`app.py`）**: Pythonが動く環境であればOSを問わず利用可能

## セットアップ

Mac/Linuxの場合:

```bash
./setup.sh
```

Python仮想環境（Homebrew版Python使用）の作成とOCRエンジン（NDLOCR-Lite）の導入を自動で行う（複数回実行しても安全）。

Windowsの場合は手動セットアップが必要。手順は [SETUP.md](./SETUP.md) のWindows向け手順を参照。

## 使い方

1. スキャンしたPDFを `PDF/<日付>/` に保存する。
2. OCRを実行してテキスト化する。

   ```bash
   ./convert_PDF2TXT.sh          # Mac/Linux
   python convert_PDF2TXT.py     # Windows（または python3）
   ```

   `.venv` の有効化は不要（`.sh`版は内部で自動的に `source .venv/bin/activate` する。`.py`版も`.venv`内のpythonを自動的に見つけて使用する）。ただし `.venv` 自体が存在しないとエラーになるため、事前に [SETUP.md](./SETUP.md) の手順で作成しておくこと。

   OCR実行デバイスは Linux+NVIDIA環境なら `cuda`、それ以外（Mac・Windows含む）は `cpu` が自動選択される（NDLOCR-Liteは `mps` 非対応）。明示的に指定したい場合は環境変数で上書きできる。

   ```bash
   OCR_DEVICE=cuda ./convert_PDF2TXT.sh
   ```

3. テキストを検索して該当PDFを開く。

   ```bash
   ./search_PDF.sh "検索したい文字"                       # Mac/Linux
   python search_PDF.py "検索したい文字"                  # Windows（または python3）
   ./search_PDF.sh "検索したい文字" 2026-08-08             # 日付で絞り込む場合
   ```

   `PDF-ocr/` 配下の `.json` を検索し、ヒットした文書の `_text.pdf`（検索可能なテキストレイヤー入りPDF）を規定のアプリケーションで開く。`_text.pdf` 自体は検索対象から除外される。第2引数に `YYYY-MM-DD` 形式の日付を指定すると、その日付フォルダ（`PDF-ocr/<日付>/`）配下のみを検索対象にできる。

## Webアプリ

CLIとは別に、ブラウザからPDFのアップロード・閲覧・検索ができるFlask製のWebアプリも用意している（`app.py`）。内部では `convert_PDF2TXT.py` の `run_one_ocr()` と `search_PDF.py` の `iter_matches()` をそのまま再利用しており、CLIと同じロジックで動作する。

```bash
source .venv/bin/activate        # Mac/Linux（Windowsは .venv\Scripts\activate）
pip install -r requirements.txt  # 初回のみ（Flaskを導入）
python app.py
```

起動後、ブラウザで `http://127.0.0.1:8000` を開く。`127.0.0.1`（localhost）限定で待ち受けており、他の端末からはアクセスできない設計。

デバッグモード（コード変更時の自動リロード、エラー時のWerkzeugデバッガ）は既定で無効。開発中に有効化したい場合は環境変数で指定する。

```bash
FLASK_DEBUG=1 python app.py
```

アップロードサイズの上限は既定10MB（リクエスト全体のサイズ）。変更したい場合は環境変数で指定する。

```bash
MAX_UPLOAD_MB=30 python app.py
```

- 日付ごとにPDFをアップロードすると、その場でOCRが実行される（`PDF/<日付>/` に保存され、`PDF-ocr/<日付>/` に `.json` と `_text.pdf` が生成される）
- 検索画面で文字列検索すると、ヒットした文書が一覧表示され（同一文書内の複数ヒットは1件に集約）、`_text.pdf` をブラウザ内で直接閲覧できる

### API（AIエージェント向け）

同じ処理を `/api/` 配下のJSON APIとしても利用できる（一覧取得・アップロード＋OCR・検索・PDF取得）。使い方は [API_USAGE.md](./API_USAGE.md) を参照。

