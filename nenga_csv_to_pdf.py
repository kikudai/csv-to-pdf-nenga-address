import argparse
import io
import os
import sys
from dataclasses import dataclass
from typing import Dict, List, Tuple

import pandas as pd
from pandas import DataFrame
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject,
                           FloatObject, NameObject, NumberObject)
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import getFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


# 同梱リソースはスクリプトの場所を基準に参照する
# （カレントディレクトリに置かれた想定外のファイルを読み込まないため）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# IPAexフォント
IPA_EX_M_TTF = os.path.join(BASE_DIR, "fonts", "IPAexfont", "ipaexm.ttf")
IPA_EX_G_TTF = os.path.join(BASE_DIR, "fonts", "IPAexfont", "ipaexg.ttf")


@dataclass(frozen=True)
class CardType:
    """はがきの種類ごとのレイアウトの違い"""
    # 表示名
    label: str
    # レイアウト確認用の背景画像
    layout_image: str
    # 差出人郵便番号の位置（年賀はがきからの横方向のずれ、ベースラインの高さ）
    owner_zip_x_offset: float
    owner_zip_y: float
    # 差出人の住所・氏名を年賀はがきの位置から下へずらす量
    owner_block_down: float = 0


# 通常はがきで差出人の住所・氏名を下げる量
OWNER_BLOCK_DOWN_NORMAL = 1.44 * cm

# はがきの種類
# 宛先の郵便番号枠は共通。差出人郵便番号枠の位置が異なる
CARD_TYPES = {
    'nenga': CardType(
        label='年賀はがき',
        layout_image=os.path.join(BASE_DIR, "layout_nenga.png"),
        owner_zip_x_offset=0,
        owner_zip_y=2 * cm,
    ),
    'normal': CardType(
        label='通常はがき（2026年発行）',
        layout_image=os.path.join(BASE_DIR, "layout_hagaki.png"),
        # 差出人郵便番号枠が年賀はがきより約14.4mm下・約0.75mm右にある
        owner_zip_x_offset=0.075 * cm,
        owner_zip_y=0.56 * cm,
        # 差出人郵便番号枠が下にある分、住所・氏名も下げてバランスをとる
        owner_block_down=OWNER_BLOCK_DOWN_NORMAL,
    ),
}
DEFAULT_CARD = 'nenga'

# 入出力ファイル
ADDRESS_LIST_CSV = 'address_list.csv'
OWNER_INFO_CSV = 'owner_info.csv'
OUTPUT_PDF = 'address.pdf'

# レイアウト画像の出し方
# screen: 画面では見えて、印刷はされない（印刷しない注釈として載せる）
# print : 画面でも印刷でも見える（試し印刷で位置を確かめるとき）
# none  : 出さない
LAYOUT_SCREEN = 'screen'
LAYOUT_PRINT = 'print'
LAYOUT_NONE = 'none'
LAYOUT_MODES = (LAYOUT_SCREEN, LAYOUT_PRINT, LAYOUT_NONE)

# はがきの大きさ
PAGE_SIZE = (10 * cm, 14.8 * cm)
# レイアウト画像の白い部分を透明にする範囲（RGBそれぞれの下限・上限）
# 注釈は文字の上に重なるので、白い部分で文字を隠さないようにする
LAYOUT_WHITE_MASK = [245, 255, 245, 255, 245, 255]
# 注釈のフラグ。Print（4）を立てないことで印刷されなくなる。
# Locked（128）で画面上で動かしたり消したりできないようにする
ANNOT_FLAG_LOCKED = 128

# CSVに必須の列
REQUIRED_COLUMNS = [
    '氏名(姓)', '氏名(名)', '郵便番号(自宅欄)',
    '自宅住所(都道府県)', '自宅住所(市区町村)', '自宅住所(番地等)',
]

# 住所1行あたりの最大文字数
ADDRESS_LINE_MAX = 16

# 番地の区切りとして扱うハイフン類
HYPHENS = '-－‐−'
# 長音記号（数字の直後のときだけ番地の区切りとして扱う）
LONG_VOWEL = 'ー'
# 数字（半角・全角・漢数字）
DIGITS = '0123456789０１２３４５６７８９〇一二三四五六七八九十'

# フォント（明朝: 住所・氏名、ゴシック: 郵便番号）
MINCHO = 'IPAexm'
GOTHIC = 'IPAexg'

# 宛先住所（1行目の列のx座標、行の間隔、文字サイズ）
SEND_ADDRESS_X = 8.7 * cm
SEND_ADDRESS_LINE_PITCH = 0.6 * cm
SEND_ADDRESS_FONT_SIZE = 14
# 宛先住所の1行目の1文字目のベースライン（下端からの高さ）と、文字の送り
SEND_ADDRESS_TOP_Y = 11.5 * cm
SEND_ADDRESS_CHAR_PITCH = 0.5 * cm
# 宛先住所の2行目以降の字下げ（文字数）
SEND_ADDRESS_INDENT_CHARS = 2
# 送り元住所（1行目の列のx座標、行の間隔、文字サイズ）
OWNER_ADDRESS_X = 2.8 * cm
OWNER_ADDRESS_LINE_PITCH = 0.5 * cm
OWNER_ADDRESS_FONT_SIZE = 10.5
# 送り元住所の1文字目のベースライン（年賀はがきの位置）と、文字の送り
OWNER_ADDRESS_TOP_Y = 8.5 * cm
OWNER_ADDRESS_CHAR_PITCH = 11

# 宛先氏名（文字サイズ、連名の横間隔）
SEND_NAME_FONT_SIZE = 20
SEND_NAME_SIDE_WIDTH = 0.8 * cm
# 宛先氏名の1文字目のベースラインと、文字の送り
SEND_NAME_TOP_Y = 10.5 * cm
SEND_NAME_CHAR_PITCH = 1 * cm
# この人数を超える連名は、この人数分の幅に収まるよう縮める
SEND_NAME_MAX_COLUMNS = 5
# 宛先氏名と住所の最小のすき間
SEND_NAME_MIN_GAP = 0.3 * cm
# 送り元氏名（文字サイズ、連名の横間隔、1文字目のベースライン、文字の送り）
OWNER_NAME_FONT_SIZE = 9.5
OWNER_NAME_SIDE_WIDTH = 0.4 * cm
OWNER_NAME_TOP_Y = 5.8 * cm
OWNER_NAME_CHAR_PITCH = 0.6 * cm
# 送り元氏名の連名人数ごとの基準x座標
OWNER_NAME_BASE_X = {
    1: 0.5 * cm,
    2: 1.1 * cm,
    3: 1.5 * cm,
}

# 郵便番号の数字の間に足す間隔
ZIPCODE_CHAR_MARGIN = 0.17 * cm
# 宛先郵便番号（1文字目の位置、文字サイズ、文字送りを測るときの文字サイズ）
SEND_ZIPCODE_X = 4.6 * cm
SEND_ZIPCODE_Y = 13 * cm
SEND_ZIPCODE_FONT_SIZE = 15
SEND_ZIPCODE_PITCH_FONT_SIZE = 24
# 送り元郵便番号（1文字目のx座標（年賀はがきの位置）、上3桁と下4桁の間に足す間隔、
# 文字サイズ、文字送りを測るときの文字サイズ）。y座標ははがきの種類ごとに CardType で持つ
OWNER_ZIPCODE_X = 0.66 * cm
OWNER_ZIPCODE_GAP = 0.15 * cm
OWNER_ZIPCODE_FONT_SIZE = 13
OWNER_ZIPCODE_PITCH_FONT_SIZE = 10

# レイアウト画像の左端のx座標
LAYOUT_IMAGE_X = 2

# 漢数字への変換表（半角・全角の数字を漢数字に、ハイフン類を縦棒に）
_KANJI_DIGITS = '〇一二三四五六七八九'
CHINESE_NUMERAL_TABLE = {
    **{ord(d): k for d, k in zip('0123456789', _KANJI_DIGITS)},
    **{ord(d): k for d, k in zip('０１２３４５６７８９', _KANJI_DIGITS)},
    **{ord(h): '|' for h in HYPHENS},
}


@dataclass(frozen=True)
class VerticalAddressStyle:
    """縦書きの住所の書式"""
    # 1行目の列のx座標、行の間隔
    x: float
    line_pitch: float
    # 文字の送り、文字サイズ
    char_pitch: float
    font_size: float
    # 番地の区切り（小さい縦棒）の文字サイズと、ずらす量
    separator_font_size: float
    separator_dx: float
    separator_dy: float = 2
    # 2行目以降の字下げ（文字数）
    indent_chars: int = 0


SEND_ADDRESS_STYLE = VerticalAddressStyle(
    x=SEND_ADDRESS_X, line_pitch=SEND_ADDRESS_LINE_PITCH,
    char_pitch=SEND_ADDRESS_CHAR_PITCH, font_size=SEND_ADDRESS_FONT_SIZE,
    separator_font_size=8, separator_dx=6,
    indent_chars=SEND_ADDRESS_INDENT_CHARS)
OWNER_ADDRESS_STYLE = VerticalAddressStyle(
    x=OWNER_ADDRESS_X, line_pitch=OWNER_ADDRESS_LINE_PITCH,
    char_pitch=OWNER_ADDRESS_CHAR_PITCH, font_size=OWNER_ADDRESS_FONT_SIZE,
    separator_font_size=6, separator_dx=5)


@dataclass(frozen=True)
class OwnerInfo:
    """送り元（差出人）の情報"""
    zipcode: str
    address: List[str]
    names: DataFrame


def new_pdf(fname=OUTPUT_PDF) -> canvas.Canvas:
    """はがきサイズのpdf Canvasを作成する（フォントも登録する）"""
    pdfmetrics.registerFont(TTFont(MINCHO, IPA_EX_M_TTF))
    pdfmetrics.registerFont(TTFont(GOTHIC, IPA_EX_G_TTF))
    return canvas.Canvas(fname, pagesize=PAGE_SIZE)


def normalize_zipcode(zipcode) -> str:
    """
    郵便番号から数字以外（ハイフン・空白など）を取り除く。
    全角数字は半角にする。
    """
    s = str(zipcode).translate(str.maketrans('０１２３４５６７８９', '0123456789'))
    return ''.join(c for c in s if c in '0123456789')


def draw_zipcode_chars(pdf: canvas.Canvas, zipcode, x: float, y: float,
                       font_size: float, pitch_font_size: float,
                       gap: float = 0):
    """
    郵便番号を1文字ずつ横に並べて描く（ハイフンは描かない。空なら何もしない）
    gap: 上3桁と下4桁の間に足す間隔
    """
    zipcode = normalize_zipcode(zipcode)
    if not zipcode:
        return

    pdf.setFont(GOTHIC, font_size)
    pitch = getFont(GOTHIC).stringWidth('0', pitch_font_size) + ZIPCODE_CHAR_MARGIN
    for i, c in enumerate(zipcode):
        pdf.drawString(x + (gap if i > 2 else 0) + pitch * i, y, c)


def draw_zipcode(pdf: canvas.Canvas, zipcode):
    """宛先郵便番号（位置ははがきの種類によらない）"""
    draw_zipcode_chars(pdf, zipcode, SEND_ZIPCODE_X, SEND_ZIPCODE_Y,
                       SEND_ZIPCODE_FONT_SIZE, SEND_ZIPCODE_PITCH_FONT_SIZE)


def draw_zipcode_owner(pdf: canvas.Canvas, zipcode,
                       card: CardType = CARD_TYPES[DEFAULT_CARD]):
    """送り元郵便番号"""
    draw_zipcode_chars(pdf, zipcode, OWNER_ZIPCODE_X + card.owner_zip_x_offset,
                       card.owner_zip_y, OWNER_ZIPCODE_FONT_SIZE,
                       OWNER_ZIPCODE_PITCH_FONT_SIZE, gap=OWNER_ZIPCODE_GAP)


def draw_image(pdf: canvas.Canvas, card: CardType = CARD_TYPES[DEFAULT_CARD],
               mask=None):
    """
    pdfにレイアウト画像を置く（同じ画像は全ページで1つを共有する）
    mask: 透明にする色の範囲（LAYOUT_WHITE_MASK など）
    """
    pdf.drawImage(card.layout_image, LAYOUT_IMAGE_X, 0, width=PAGE_SIZE[0],
                  height=PAGE_SIZE[1], mask=mask)


def layout_only_pdf(card: CardType) -> bytes:
    """レイアウト画像だけを載せた1ページのPDF（白い部分は透明）を作る"""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=PAGE_SIZE)
    draw_image(pdf, card, mask=LAYOUT_WHITE_MASK)
    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def add_screen_only_layout(pdf_data: bytes, card: CardType) -> PdfWriter:
    """
    各ページに、画面では見えて印刷はされない注釈としてレイアウト画像を載せる
    """
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf_data)))
    layout_page = PdfReader(io.BytesIO(layout_only_pdf(card))).pages[0]
    page_rect = ArrayObject([FloatObject(0), FloatObject(0),
                             *(FloatObject(v) for v in PAGE_SIZE)])

    # 注釈の見た目（Form XObject）。全ページで1つを共有する
    form = DecodedStreamObject()
    form.set_data(layout_page.get_contents().get_data())
    form.update({
        NameObject("/Type"): NameObject("/XObject"),
        NameObject("/Subtype"): NameObject("/Form"),
        NameObject("/BBox"): page_rect,
        NameObject("/Resources"): layout_page["/Resources"].get_object().clone(writer),
    })
    # Form XObject はストリームなので間接オブジェクトとして登録する
    form_ref = writer._add_object(form)

    for page in writer.pages:
        writer.add_annotation(page, DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject("/Stamp"),
            NameObject("/Rect"): page_rect.clone(writer),
            NameObject("/F"): NumberObject(ANNOT_FLAG_LOCKED),
            NameObject("/AP"): DictionaryObject({NameObject("/N"): form_ref}),
        }))
    return writer


def name_columns_layout(count: int, base_x_table: Dict[int, float],
                        side_width: float, font_size: float
                        ) -> Tuple[float, float, float]:
    """
    連名の人数から (基準x座標, 連名の横間隔, 文字サイズ) を返す。
    表にない人数のときは、最大人数のレイアウトの幅に収まるよう間隔と文字を縮める。
    """
    if count in base_x_table:
        return base_x_table[count], side_width, font_size

    max_count = max(base_x_table)
    scale = (max_count - 1) / (count - 1)
    return base_x_table[max_count], side_width * scale, font_size * scale


def send_name_layout(count: int, address_line_count: int
                     ) -> Tuple[float, float, float]:
    """
    宛先氏名の (一番右の列のx座標, 連名の横間隔, 文字サイズ) を返す。
    宛先住所の一番左の列と、送り元住所の一番右の列の、ちょうど真ん中に氏名の列全体がくるよう配置する。
    連名が多い・住所の行が多いなどで間に収まらないときは、文字と間隔を縮める。
    """
    side_width = SEND_NAME_SIDE_WIDTH
    font_size = SEND_NAME_FONT_SIZE
    if count > SEND_NAME_MAX_COLUMNS:
        scale = (SEND_NAME_MAX_COLUMNS - 1) / (count - 1)
        side_width *= scale
        font_size *= scale

    # 宛先住所の一番左の列の左端
    right = SEND_ADDRESS_X - SEND_ADDRESS_LINE_PITCH * (max(address_line_count, 1) - 1)
    # 送り元住所の一番右の列（1行目）の右端
    left = OWNER_ADDRESS_X + OWNER_ADDRESS_FONT_SIZE

    # 氏名の列全体の幅
    block_width = side_width * (count - 1) + font_size
    available = right - left - SEND_NAME_MIN_GAP * 2
    if 0 < available < block_width:
        scale = available / block_width
        side_width *= scale
        font_size *= scale
        block_width = available

    center = (left + right) / 2
    base_x = center + block_width / 2 - font_size
    return base_x, side_width, font_size


def build_names(rows: List[List[str]]) -> DataFrame:
    """
    連名のリスト（[姓, 名, (敬称)] のリスト）から、姓・名ともに空の行を除いたDataFrameを作る
    """
    cleaned = [[str(v).strip() for v in row] for row in rows]
    cleaned = [row for row in cleaned if row[0] or row[1]]
    return DataFrame(data=cleaned).reset_index(drop=True)


def edit_names(df_name: DataFrame) -> List[str]:
    """
    連名の姓・名の文字数をそろえ、1人ずつの氏名文字列にする
    （姓が空のときは全角スペースで埋め、名が短いときは全角スペースで埋める）
    """
    df_name = df_name.fillna('')
    max_sei = df_name[0].map(len).max()
    max_mei = df_name[1].map(len).max()

    names = []
    for sei, mei, *rest in df_name.values:
        names.append((sei or '　' * max_sei) + mei.ljust(max_mei, '　') + ''.join(rest))
    return names


def draw_name_columns(pdf: canvas.Canvas, df_names: DataFrame, base_x: float,
                      side_width: float, font_size: float,
                      top_y: float, char_pitch: float):
    """連名を1人1列の縦書きで、右の列から順に描く"""
    pdf.setFont(MINCHO, font_size)
    for col, name in enumerate(edit_names(df_names)):
        x = base_x - side_width * col
        for i, c in enumerate(name):
            pdf.drawString(x, top_y - char_pitch * i, c)


def draw_send_name(pdf: canvas.Canvas, df_send_name: DataFrame,
                   address_line_count: int = 1):
    """
    宛先の氏名（連名にも対応）
    address_line_count: 宛先住所の行数（氏名を住所と送り元住所の真ん中に置くために使う）
    """
    if len(df_send_name) == 0:
        return
    base_x, side_width, font_size = send_name_layout(
        len(df_send_name), address_line_count)
    draw_name_columns(pdf, df_send_name, base_x, side_width, font_size,
                      SEND_NAME_TOP_Y, SEND_NAME_CHAR_PITCH)


def draw_name_owner(pdf: canvas.Canvas, names: DataFrame, down: float = 0):
    """
    送り元氏名（連名にも対応）
    down: 年賀はがきの位置から下へずらす量
    """
    if len(names) == 0:
        return
    base_x, side_width, font_size = name_columns_layout(
        len(names), OWNER_NAME_BASE_X,
        side_width=OWNER_NAME_SIDE_WIDTH, font_size=OWNER_NAME_FONT_SIZE)
    draw_name_columns(pdf, names, base_x, side_width, font_size,
                      OWNER_NAME_TOP_Y - down, OWNER_NAME_CHAR_PITCH)


def edit_address(address: List, max_len: int = ADDRESS_LINE_MAX) -> List[str]:
    """
    住所の各要素（都道府県・市区町村・番地等・建物名）を、
    つなげると max_len 文字を超えるときに、要素の前で改行して整形する。
    （番地などが途中で切れないよう、要素の途中では改行しない）
    """
    lines = []
    current = ""

    for part in address:
        part = str(part).strip()
        if not part:
            continue

        if current and len(current) + len(part) > max_len:
            lines.append(current)
            current = ""

        current += part

    if current:
        lines.append(current)
    return lines


def chinese_numeral(s: str) -> str:
    """数字（半角・全角）を漢数字に、ハイフン類を縦棒に変換する"""
    return s.translate(CHINESE_NUMERAL_TABLE)


def to_vertical_chars(line: str) -> List[Tuple[str, bool]]:
    """
    住所1行を縦書き用の文字に変換し、(文字, 番地の区切りか) のリストを返す。
    - ハイフン類、および数字の直後の長音記号は番地の区切り（小さい縦棒）にする
    - それ以外の長音記号（例: センター）は縦書き用の縦棒にする
    - 数字は漢数字にする
    """
    result = []
    prev = ''
    for c in line:
        if c in HYPHENS or (c == LONG_VOWEL and prev and prev in DIGITS):
            result.append(('|', True))
        elif c == LONG_VOWEL:
            result.append(('｜', False))
        else:
            result.append((chinese_numeral(c), False))
        prev = c
    return result


def draw_vertical_address(pdf: canvas.Canvas, address: List[str],
                          style: VerticalAddressStyle, top_y: float):
    """
    住所を1行1列の縦書きで、右の列から順に描く
    top_y: 1行目の1文字目のベースライン（2行目以降は style.indent_chars 文字分下げる）
    """
    for line_no, line in enumerate(address):
        x = style.x - style.line_pitch * line_no
        line_top = top_y
        if line_no > 0:
            line_top -= style.char_pitch * style.indent_chars

        for i, (c, is_separator) in enumerate(to_vertical_chars(line)):
            y = line_top - style.char_pitch * i
            # 番地の区切りは小さくして、列の中央に寄せる
            if is_separator:
                pdf.setFont(MINCHO, style.separator_font_size)
                pdf.drawString(x + style.separator_dx, y + style.separator_dy, c)
            else:
                pdf.setFont(MINCHO, style.font_size)
                pdf.drawString(x, y, c)


def draw_send_address(pdf: canvas.Canvas, address: List[str]):
    """宛先住所（2行目以降は字下げする）"""
    draw_vertical_address(pdf, address, SEND_ADDRESS_STYLE, SEND_ADDRESS_TOP_Y)


def draw_send_address_owner(pdf: canvas.Canvas, address: List[str], down: float = 0):
    """
    送り元住所
    down: 年賀はがきの位置から下へずらす量
    """
    draw_vertical_address(pdf, address, OWNER_ADDRESS_STYLE,
                          OWNER_ADDRESS_TOP_Y - down)


def draw_owner_info(pdf: canvas.Canvas, owner_info: OwnerInfo,
                    card: CardType = CARD_TYPES[DEFAULT_CARD]):
    """送り元情報（郵便番号・住所・氏名）"""
    draw_zipcode_owner(pdf, owner_info.zipcode, card)
    draw_send_address_owner(pdf, owner_info.address, card.owner_block_down)
    draw_name_owner(pdf, owner_info.names, card.owner_block_down)


def get_value(row, column: str) -> str:
    """行から列の値を文字列で取り出す（列が無いときは空文字）"""
    value = row.get(column, '')
    if pd.isna(value):
        return ''
    return str(value).strip()


def read_address_csv(path: str) -> DataFrame:
    """
    はがきデザインキット形式のCSVを読み込む。
    全列を文字列として読み込み、空欄は空文字にする（郵便番号の先頭の0が消えるのを防ぐ）。
    文字コードは UTF-8 を優先し、読めないときは Shift_JIS（CP932）で読み込む。
    """
    try:
        df = pd.read_csv(path, dtype=str, keep_default_na=False,
                         encoding='utf-8-sig')
    except UnicodeDecodeError:
        df = pd.read_csv(path, dtype=str, keep_default_na=False,
                         encoding='cp932')
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{path} に必要な列がありません: {', '.join(missing)}")
    return df


def address_parts(row) -> List[str]:
    """住所の要素（都道府県・市区町村・番地等・建物名）"""
    return [
        get_value(row, '自宅住所(都道府県)'),
        get_value(row, '自宅住所(市区町村)'),
        get_value(row, '自宅住所(番地等)'),
        get_value(row, '自宅住所(建物名)'),
    ]


def build_send_names(row) -> DataFrame:
    """宛先の氏名（本人と連名1〜6）"""
    rows = [[get_value(row, '氏名(姓)'), get_value(row, '氏名(名)'),
             get_value(row, '敬称')]]
    for n in range(1, 7):
        area = '自宅欄' if n <= 3 else '会社欄'
        rows.append([
            get_value(row, f'連名{n}(姓:{area})'),
            get_value(row, f'連名{n}(名:{area})'),
            get_value(row, f'連名{n}(敬称:{area})'),
        ])
    return build_names(rows)


def build_owner_names(row) -> DataFrame:
    """送り元の氏名（本人と連名1〜2）"""
    rows = [[get_value(row, '氏名(姓)'), get_value(row, '氏名(名)')]]
    for n in range(1, 3):
        rows.append([
            get_value(row, f'連名{n}(姓:自宅欄)'),
            get_value(row, f'連名{n}(名:自宅欄)'),
        ])
    return build_names(rows)


def build_owner_info(row) -> OwnerInfo:
    """送り元CSVの行から送り元情報を作る"""
    return OwnerInfo(
        zipcode=get_value(row, '郵便番号(自宅欄)'),
        address=edit_address(address_parts(row)),
        names=build_owner_names(row),
    )


def create_pdf(df_send: DataFrame, df_owner: DataFrame,
               layout: str = LAYOUT_SCREEN, fname: str = OUTPUT_PDF,
               card: str = DEFAULT_CARD):
    """
    宛名PDFを作成する
    layout: レイアウト画像の出し方（LAYOUT_MODES のいずれか）
    card: はがきの種類（CARD_TYPES のキー）
    """
    if layout not in LAYOUT_MODES:
        raise ValueError(f"layout は {', '.join(LAYOUT_MODES)} のいずれかです: {layout}")
    card_type = CARD_TYPES[card]
    if len(df_owner) == 0:
        raise ValueError(f"{OWNER_INFO_CSV} に送り元の行がありません")

    owner_info = build_owner_info(df_owner.iloc[0])

    buf = io.BytesIO()
    pdf = new_pdf(buf)
    for _, row in df_send.iterrows():
        if layout == LAYOUT_PRINT:
            draw_image(pdf, card_type)

        # 宛先
        send_address = edit_address(address_parts(row))
        draw_zipcode(pdf, get_value(row, '郵便番号(自宅欄)'))
        draw_send_address(pdf, send_address)
        draw_send_name(pdf, build_send_names(row), len(send_address))

        # 送り元
        draw_owner_info(pdf, owner_info, card_type)

        pdf.showPage()
    pdf.save()

    # PDF保存
    with open(fname, 'wb') as f:
        if layout == LAYOUT_SCREEN:
            add_screen_only_layout(buf.getvalue(), card_type).write(f)
        else:
            f.write(buf.getvalue())


def main(argv=None) -> int:
    # コマンドライン引数
    parser = argparse.ArgumentParser()
    # 省略時は、画面ではレイアウトが見えて、印刷では文字だけが出る
    layout_group = parser.add_mutually_exclusive_group()
    layout_group.add_argument(
        "--layout", dest="layout", action="store_const", const=LAYOUT_PRINT,
        default=LAYOUT_SCREEN,
        help="レイアウトも印刷する（普通紙に試し印刷して位置を確かめるとき）")
    layout_group.add_argument(
        "--no-layout", dest="layout", action="store_const", const=LAYOUT_NONE,
        help="レイアウトを画面にも出さない")
    parser.add_argument(
        "--card", choices=list(CARD_TYPES), default=DEFAULT_CARD,
        help="はがきの種類（" + "、".join(
            f"{k}: {v.label}" for k, v in CARD_TYPES.items())
        + f"。省略時は {DEFAULT_CARD}）")
    args = parser.parse_args(argv)

    try:
        df_send = read_address_csv(ADDRESS_LIST_CSV)
        df_owner = read_address_csv(OWNER_INFO_CSV)
        create_pdf(df_send, df_owner, args.layout, card=args.card)
    except FileNotFoundError as e:
        print(f"ファイルが見つかりません: {e.filename}", file=sys.stderr)
        return 1
    except PermissionError as e:
        print(f"ファイルに書き込めません（PDFを開いている場合は閉じてください）: {e.filename}",
              file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("CSVファイルを読み込めません。文字コードを UTF-8 または Shift_JIS にしてください。",
              file=sys.stderr)
        return 1
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
