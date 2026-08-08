# 環境構築手順（Python仮想環境）

## 概要

`convert_PDF2TXT.sh` は内部で `source .venv/bin/activate` を実行しており、
プロジェクトルート直下に `.venv` という名前のPython仮想環境が存在することを
前提としています。本ドキュメントでは、Homebrewでインストールした Python を
使ってこの `.venv` を作成する手順に加え、OCRエンジンとして採用する
[NDLOCR-Lite](https://github.com/ndl-lab/ndlocr-lite) の導入手順を説明します。

NDLOCR-Liteは国立国会図書館が公開するOCRエンジンで、GPUを必要とせずCPUで
高速に動作する点、macOS（Apple Silicon）が公式動作確認環境に含まれる点から、
GPU/CUDA前提の `yomitoku` に代わって採用します。

## 自動セットアップスクリプト

以下の1〜6章の手順は `setup.sh` として自動化されています。

```bash
./setup.sh
```

`.venv` や `ndlocr-lite/` が既に存在する場合は該当処理をスキップするため、
複数回実行しても安全です。以降の章は `setup.sh` が内部で行っている処理の
詳細・手動実行する場合の手順・トラブルシューティング用の説明です。

## 1. 前提条件の確認

Homebrewが導入済みか確認します。

```bash
brew --version
```

対象のPython（`python@3.12`）が導入済みか確認します。

```bash
brew list --versions python@3.12
```

未導入の場合はインストールします。

```bash
brew install python@3.12
```

## 2. brew Pythonのパス確認

brewでインストールしたPythonの実体パスを確認します。

```bash
brew --prefix python@3.12
# => /opt/homebrew/opt/python@3.12
```

macOSにはシステム標準の `/usr/bin/python3`（バージョンが古い場合が多い）が
別途存在するため、`python3` コマンドをそのまま使うとどちらが呼ばれるか
曖昧になります。仮想環境作成時は、brew版のPythonをフルパスで指定してください。

```bash
/opt/homebrew/opt/python@3.12/bin/python3.12 --version
```

## 3. 仮想環境の作成

プロジェクトルート（`convert_PDF2TXT.sh` と同じ階層）で実行します。

```bash
cd ~/path/to/PDFSearch
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv
```

`convert_PDF2TXT.sh` が `.venv` という名前を直接参照しているため、
ディレクトリ名は変更しないでください。

## 4. 仮想環境の有効化

```bash
source .venv/bin/activate
```

有効化されると、プロンプトの先頭に `(.venv)` が表示されます。
以下のコマンドでbrewのPython 3.12が使われていることを確認できます。

```bash
which python3
# => .../PDFSearch/.venv/bin/python3

python3 --version
# => Python 3.12.13
```

## 5. pipの更新

仮想環境を有効化した状態で実行します。

```bash
pip install --upgrade pip
```

## 6. NDLOCR-Liteの導入

`.venv` を有効化した状態（プロンプトに `(.venv)` が表示されている状態）で
作業します。

プロジェクトルート直下にNDLOCR-Liteのリポジトリをクローンします。

```bash
cd ~/path/to/PDFSearch
git clone https://github.com/ndl-lab/ndlocr-lite
```

依存パッケージをインストールします。

```bash
cd ndlocr-lite
pip install -r requirements.txt
```

`requirements.txt` は環境ごとにパッケージを出し分けており、macOS（darwin）
では自動的に `onnxruntime==1.23.2` が選択されます。インストール後、以下で
バージョンを確認できます。

```bash
pip show onnxruntime
```

CLIが起動できることを確認します。

```bash
cd src
python3 ocr.py --help
```

ヘルプメッセージが表示されれば導入完了です。実際にOCRを実行する場合は
以下のように画像・PDFを含むディレクトリと出力先を指定します。

```bash
python3 ocr.py --sourcedir <PDF等を含むディレクトリ> --output <出力先ディレクトリ>
```

`--device` は `cpu` または `cuda` のみ指定可能です（`mps` は未対応）。
`convert_PDF2TXT.sh` はこのCLIを `--device cpu` （Mac／GPUなし環境の場合）
かつ `--json-only`（`.json` と `_text.pdf` のみ出力）で呼び出します。

## 7. 仮想環境の無効化

作業が終わったら無効化します。

```bash
deactivate
```

無効化後は `which python3` の結果がシステム標準（`/usr/bin/python3`）などに
戻ることを確認してください。

## Webアプリ（Flask）を使う場合

`app.py`（ブラウザからアップロード・検索できるWebアプリ）を使う場合は、
`.venv` を有効化した状態で追加の依存関係（Flask）をインストールします。
Mac/Linux・Windows共通の手順です。

```bash
pip install -r requirements.txt
```

起動方法・使い方は [README.md](./README.md) の「Webアプリ」章を参照してください。

## Windows向け手順

上記1〜7章はMac（Homebrew）向けの手順です。WindowsにはHomebrewに相当する
共通パッケージマネージャが無いため、以下の手順で環境を構築してください。
また `convert_PDF2TXT.sh` / `search_PDF.sh` はBashスクリプトのためWindowsでは
実行できません。同じ動作をするPython版（`convert_PDF2TXT.py` / `search_PDF.py`）
を代わりに使用してください（使い方は [README.md](./README.md) を参照）。

1. Python 3.10以上を導入します。[python.org](https://www.python.org/downloads/)
   からインストーラを取得して実行してください（インストール時に
   「Add python.exe to PATH」を必ずチェックしてください）。

   ```powershell
   python --version
   ```

2. プロジェクトルートで仮想環境を作成します。

   ```powershell
   python -m venv .venv
   ```

3. 仮想環境を有効化します。

   ```powershell
   .venv\Scripts\activate
   ```

   PowerShellの実行ポリシーでブロックされる場合は、コマンドプロンプトで
   `.venv\Scripts\activate.bat` を使うか、
   `Set-ExecutionPolicy -Scope Process RemoteSigned` 等で許可してください。

4. pipを更新します。

   ```powershell
   pip install --upgrade pip
   ```

5. NDLOCR-Liteを導入します。

   ```powershell
   git clone https://github.com/ndl-lab/ndlocr-lite
   cd ndlocr-lite
   pip install -r requirements.txt
   cd ..
   ```

6. CLIが起動できることを確認します。

   ```powershell
   python ndlocr-lite\src\ocr.py --help
   ```

## 補足

- `.gitignore` には `.venv/`・`ndlocr-lite/`・`PDF/`・`PDF-ocr/` が設定済みです。
  これらはOCRエンジンや仮想環境、スキャン文書そのもの（機密情報を含みうる）
  であり、git管理対象には含めません。
- `convert_PDF2TXT.sh` は本手順で導入した `ndlocr-lite/src/ocr.py` を
  `--json-only` オプション付きで呼び出す実装になっています。実行すると
  `PDF/` 配下のPDFに対応する `.json`（検索用テキスト）と `_text.pdf`
  （検索可能なテキストレイヤー入りPDF）が `PDF-ocr/` 配下に生成されます。
  `search_PDF.sh` はこの `_text.pdf` を検索結果として開きます。
