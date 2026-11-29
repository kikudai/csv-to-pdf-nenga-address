# 年賀状宛名 csv の pdf 化
csvファイル（はがきデザインキット）から、年賀状宛名をpdfにして印刷できるようにする。

## 概要
はがきデザインキットが機能停止してしまい、過去のcsvなど利用できなくなっていた。
これはもう python で印刷するしかない。

## 機能
はがきデザインキットから書き出した宛名csvをpdfにする

## サンプルコマンド
```
# 年賀はがき用のpdf出力（画面ではレイアウトが見え、印刷すると文字だけが出る）
mise run pdf

# 通常はがき（2026年発行）用のpdf出力
mise run pdf:normal
```
作成したpdfは、開くとはがきのレイアウト（郵便番号枠など）が重なって見えるので位置を確かめられ、
そのまま印刷すればレイアウトは出ずに文字だけが印字されます。
## サンプル
同じpdfを、画面で見たとき（左）と印刷したとき（右）です。上が年賀はがき（`mise run pdf`）、下が通常はがき（`mise run pdf:normal`）。
画面では郵便番号枠などのレイアウトが重なって見え、印刷すると文字だけが出ます。

![サンプル（画面で見たときと印刷したとき）](sample_nenga.png)

## 事前準備
Python は [mise](https://mise.jdx.dev/) で導入します。
mise はプロジェクトごとに Python などのツールのバージョンを管理するツールで、
このプロジェクトでは `mise.toml` に Python・uv・仮想環境（.venv）・実行タスクを定義しています。

### 1. mise のインストール
OS に合わせてインストールします（詳しくは [公式の手順](https://mise.jdx.dev/getting-started.html)）。

```
# Linux / macOS（~/.local/bin/mise にインストールされる）
curl https://mise.run | sh

# macOS（Homebrew を使う場合）
brew install mise

# Windows（winget を使う場合）
winget install jdx.mise
```

### 2. シェルで mise を有効にする
使っているシェルの設定ファイルに追記し、ターミナルを開き直します。
有効にすると、このプロジェクトのディレクトリに入ったときに Python と仮想環境が自動で使われます。

```
# bash
echo 'eval "$(~/.local/bin/mise activate bash)"' >> ~/.bashrc

# zsh
echo 'eval "$(~/.local/bin/mise activate zsh)"' >> ~/.zshrc

# fish
echo '~/.local/bin/mise activate fish | source' >> ~/.config/fish/config.fish
```

Windows（PowerShell）の場合は、`notepad $PROFILE` で開いたファイルに次の1行を追記します。
```
(&mise activate pwsh) | Out-String | Invoke-Expression
```

Homebrew・winget でインストールした場合は、`~/.local/bin/mise` を `mise` に読み替えてください。
インストールできたかは次のコマンドで確認できます。
```
mise --version
mise doctor
```

### 3. Python のインストール
```
git clone https://github.com/kikudai/csv-to-pdf-nenga-address.git
cd csv-to-pdf-nenga-address

mise trust       # mise.toml を信頼する（初回のみ）
mise install     # mise.toml に書かれた Python（3.12）と uv をインストール

python --version # Python 3.12.x と表示されればOK
```

* Python 3.12 以上で動作します。別のバージョンを使う場合は `mise.toml` の `python = "3.12"` を変更してください（例：`"3.15"`）
* ライブラリは、PDF作成・テストの前に仮想環境（.venv）へ自動でインストールされます。手動で入れる場合は `mise run install`
* レイアウト確認用の背景画像 `layout_nenga.png`・`layout_hagaki.png` は `python scripts/make_layout_image.py` で作り直せます
* VS Code の Dev Containers を使う場合は `.devcontainer/` の設定（Python 3.15 / Debian 13 trixie）でも環境を作れます

## コマンド実行
owner_info.csv、address_list.csv を nenga_csv_to_pdf.py と同じディレクトリ配下においてコマンド実行する。
address_list.csv は、はがきデザインキットから書き出したcsvファイルのことです。
owner_info.csv はサンプルcsvを参考に自身の住所・氏名の csv を作成してください。
```
# まずはサンプルcsvファイルをコピー（同名ファイルがあれば上書きしない）
mise run sample

# コマンド実行後、address.pdf が作成される
mise run pdf                # 年賀はがき用
mise run pdf:normal         # 通常はがき（2026年発行）用

# レイアウトも印刷したいとき（普通紙に試し印刷して、はがきと重ねて位置を確かめる）
mise run pdf:layout
mise run pdf:normal:layout

# タスク一覧
mise tasks
```

mise をシェルで有効にしていれば、`python nenga_csv_to_pdf.py --card normal` のように直接実行することもできます。

### レイアウトの出し方
| オプション | 画面で見たとき | 印刷したとき | mise のタスク |
|---|---|---|---|
| （省略時） | レイアウトが見える | 文字だけ | `pdf` / `pdf:normal` |
| `--layout` | レイアウトが見える | レイアウトも印刷される | `pdf:layout` / `pdf:normal:layout` |
| `--no-layout` | 文字だけ | 文字だけ | — |

省略時は、レイアウト画像を「印刷しない注釈」としてpdfに載せています。
Adobe Acrobat Reader・Chrome や Edge のpdf表示・Firefox・macOS のプレビューなど、一般的なビューアではそのまま印刷すれば文字だけが出ます。
印刷画面に「注釈を印刷する」「注釈とフォーム」などの設定があるビューアで、注釈も印刷する設定にするとレイアウトが印刷されることがあります。
その場合は「文書のみ」などに切り替えるか、`--no-layout` で作成してください。

### はがきの種類
`--card` オプションで、はがきの種類に合わせて差出人（郵便番号・住所・氏名）の位置を切り替えます（宛先の位置はどちらも同じです）。
通常はがきでは、差出人郵便番号枠が下にある分、差出人の住所・氏名も同じだけ下げています。

| `--card` | はがき | 差出人郵便番号枠 | mise のタスク |
|---|---|---|---|
| `nenga`（省略時） | 年賀はがき | 下端から約20mm | `pdf` / `pdf:layout` |
| `normal` | 通常はがき（2026年発行。料額印面が左上） | 下端から約5mm | `pdf:normal` / `pdf:normal:layout` |

通常はがきを年賀状として出す場合は、料額印面の下に「年賀」と赤字で書き添えてください。

## テスト
```
mise run test    # 開発用ライブラリ（pytest）のインストールとテスト実行
```

## 注意事項
* csvファイル（年賀状住所、送り元情報）の文字コードは UTF-8 または Shift_JIS（はがきデザインキットから書き出したままでOK）
* はじめて使うはがきの種類やプリンタでは、はがきに印刷する前に普通紙へ試し印刷して位置を確かめる
* pdf を Adobe acrobat reader DC などで開きっぱなしのとき、コマンド実行するとエラーになるので閉じて実行する
* 宛先の連名は本人を含めて7名（連名6）まで、送り元の連名は3名（連名2）まで出力する。宛先が6名以上のときは文字を小さくして収める

## ライセンス
* このプロジェクトのソースコード・設定ファイル・サンプルcsv・画像（`layout_nenga.png`・`layout_hagaki.png`・`sample_nenga.png`）は [BSD Zero Clause License（0BSD）](LICENSE) です。
  著作権表示も不要で、商用・非商用を問わず自由に使用・改変・再配布できます。
* 次のファイルは 0BSD の対象外です。権利者の条件に従ってください。
  * `fonts/IPAexfont/`：IPAexフォント 004.01（[IPAフォントライセンスv1.0](fonts/IPAexfont/IPA_Font_License_Agreement_v1.0.txt)）

## 感想
* 作成期間約2日、本当は半日くらいで作りたかった
* ここのコードをもとに作成しました。ありがたや。これがなければ、もう1日くらいかかっていそう  
https://github.com/satemochi/saaaaah/blob/master/misc/new_year_card/write_address.py 
* 恥ずかしコード、リファクタリングすれば半分くらいのコードになりそう
