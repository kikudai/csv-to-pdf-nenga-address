# 年賀状宛名 csv の pdf 化
csvファイル（はがきデザインキット）から、年賀状宛名をpdfにして印刷できるようにする。

## 概要
はがきデザインキットが機能停止してしまい、過去のcsvなど利用できなくなっていた。
これはもう python で印刷するしかない。

## 機能
はがきデザインキットから書き出した宛名csvをpdfにする

## サンプルコマンド
```
# 年賀状レイアウト付きでpdf出力（pdfでレイアウト確認をしたいとき）
python nenga_csv_to_pdf.py --layout

# 年賀状レイアウトなしでpdf出力（はがき宛名面印刷をするとき）
python nenga_csv_to_pdf.py
```
## サンプル
![sample_nenga](https://github.com/kikudai/csv-to-pdf-nenga-address/blob/main/sample_nenga.png)

## 事前準備
### python のインストール
* [Python環境構築ガイド - python.jp](https://www.python.jp/install/install.html) などを参考に python をインストール
* Python 3.12 以上が必要（3.15 で動作確認）
* VS Code の Dev Containers を使う場合は `.devcontainer/` の設定（Python 3.15 / Debian 13 trixie）で環境を作れます

### コマンド実行環境構築
```
git clone https://github.com/kikudai/csv-to-pdf-nenga-address.git
cd csv-to-pdf-nenga-address

# ライブラリインストール
pip install -r requirements.txt
```

### mise で実行する場合
[mise](https://mise.jdx.dev/) を使うと、Python・uv・仮想環境（.venv）の準備からPDF作成までをタスクで実行できます。
ライブラリは PDF 作成・テストの前に自動でインストールされます。
```
mise trust       # 初回のみ（mise.toml を信頼する）
mise install     # 初回のみ（Python と uv を入れる）

mise run sample      # サンプルcsvをコピー（同名ファイルがあれば上書きしない）
mise run pdf:layout  # レイアウト付きでpdf出力（確認用）
mise run pdf         # レイアウトなしでpdf出力（はがき印刷用）
mise run test        # テスト実行

mise tasks       # タスク一覧
```

### コマンド実行
owner_info.csv、address_list を nenga_csv_to_pdf.py と同じディレクトリ配下においてコマンド実行する。
address_list.csv は、はがきデザインキットから書き出したcsvファイルのことです。
owner_info.csv はサンプルcsvを参考に自身の住所・氏名の csv を作成してください。
```
# まずはサンプルcsvファイルをコピー
cp ./sample_csv/*.csv ./

# コマンド実行後、address.pdf が作成される
python nenga_csv_to_pdf.py --layout
```

## テスト
```
# 開発用ライブラリ（pytest）のインストール
pip install -r requirements-dev.txt

# テスト実行
python -m pytest
```

## 注意事項
* csvファイル（年賀状住所、送り元情報）の文字コードは utf8 にする
* pdf を Adobe acrobat reader DC などで開きっぱなしのとき、コマンド実行するとエラーになるので閉じて実行する
* 宛先の連名は本人を含めて7名（連名6）まで、送り元の連名は3名（連名2）まで出力する。宛先が6名以上のときは文字を小さくして収める

## ライセンス
* このプロジェクトのソースコード・設定ファイル・サンプルcsv は [BSD Zero Clause License（0BSD）](LICENSE) です。
  著作権表示も不要で、商用・非商用を問わず自由に使用・改変・再配布できます。
* 次のファイルは 0BSD の対象外です。それぞれの権利者の条件に従ってください。
  * `fonts/IPAexfont/`：IPAexフォント 004.01（[IPAフォントライセンスv1.0](fonts/IPAexfont/IPA_Font_License_Agreement_v1.0.txt)）
  * `layout_nenga.png`・`sample_nenga.png`：年賀はがきのデザイン（© DISNEY など第三者の著作物を含む）。レイアウト確認用

## 感想
* 作成期間約2日、本当は半日くらいで作りたかった
* ここのコードをもとに作成しました。ありがたや。これがなければ、もう1日くらいかかっていそう  
https://github.com/satemochi/saaaaah/blob/master/misc/new_year_card/write_address.py 
* 恥ずかしコード、リファクタリングすれば半分くらいのコードになりそう
