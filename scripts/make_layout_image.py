"""
はがきのレイアウト確認用の背景画像を作成する。

- layout_nenga.png  : 年賀はがき
- layout_hagaki.png : 通常はがき（2026年発行）

はがき（100mm × 148mm）に、郵便番号枠・差出人郵便番号枠・「郵便はがき」などの表示を描く。
郵便番号枠の位置・大きさは、実物のはがきを測った値に合わせている。

使い方:
    python scripts/make_layout_image.py
"""
import os
from dataclasses import dataclass
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_PATH = os.path.join(ROOT_DIR, "fonts", "IPAexfont", "ipaexg.ttf")

# 1mm あたりのピクセル数
PX_PER_MM = 8
# はがきの大きさ（mm）
CARD_WIDTH_MM = 100
CARD_HEIGHT_MM = 148

RED = (220, 50, 47)
STAMP_BLUE = (120, 180, 230)
BORDER_GRAY = (200, 200, 200)
WHITE = (255, 255, 255)

# 宛先の郵便番号枠（左端x mm, 外寸の幅 mm, 線の太さ mm）。上3桁は太線、下4桁は細線
ZIP_FRAMES = [(44.0, 6.6, 0.45), (51.0, 6.6, 0.45), (58.0, 6.6, 0.45),
              (65.8, 6.3, 0.25), (72.6, 6.3, 0.25), (79.4, 6.3, 0.25),
              (86.2, 6.3, 0.25)]
ZIP_TOP_MM = 11.5
ZIP_HEIGHT_MM = 8.8

# 差出人郵便番号枠（年賀はがきの位置。左端x mm）
OWNER_ZIP_LEFTS = [5.6, 9.6, 13.6, 18.7, 22.7, 26.7, 30.7]
OWNER_ZIP_WIDTH_MM = 4.0
OWNER_ZIP_HEIGHT_MM = 6.6


@dataclass
class CardLayout:
    """はがきの種類ごとの描画内容"""
    filename: str
    # 差出人郵便番号枠の上端 mm と、年賀はがきからの横方向のずれ mm
    owner_zip_top_mm: float
    owner_zip_x_offset_mm: float = 0.0
    # 「年賀」の表示位置（x, y）mm。表示しないときは None
    nenga_label_mm: Optional[Tuple[float, float]] = None
    # 料額印面（切手部分）の位置（左, 上, 右, 下）mm。無いときは None
    stamp_box_mm: Optional[Tuple[float, float, float, float]] = None


CARD_LAYOUTS = [
    CardLayout(
        filename="layout_nenga.png",
        owner_zip_top_mm=122.2,
        nenga_label_mm=(15.5, 53.2),
    ),
    CardLayout(
        filename="layout_hagaki.png",
        # 差出人郵便番号枠が年賀はがきより約14.4mm下・約0.75mm右にある
        owner_zip_top_mm=136.6,
        owner_zip_x_offset_mm=0.75,
        stamp_box_mm=(11.2, 11.0, 31.2, 33.5),
    ),
]


def mm(v: float) -> int:
    """mm をピクセルに変換する"""
    return round(v * PX_PER_MM)


def dashed_rect(draw: ImageDraw.ImageDraw, box, dash: int, gap: int,
                width: int, fill):
    """破線の四角形を描く"""
    x0, y0, x1, y1 = box
    for (sx, sy, ex, ey) in [(x0, y0, x1, y0), (x1, y0, x1, y1),
                             (x0, y1, x1, y1), (x0, y0, x0, y1)]:
        length = max(ex - sx, ey - sy)
        pos = 0
        while pos < length:
            end = min(pos + dash, length)
            if sx == ex:
                draw.line([(sx, sy + pos), (sx, sy + end)], fill=fill, width=width)
            else:
                draw.line([(sx + pos, sy), (sx + end, sy)], fill=fill, width=width)
            pos += dash + gap


def spaced_text(draw: ImageDraw.ImageDraw, x: int, y: int, text: str,
                font, pitch: int, fill):
    """1文字ずつ間隔をあけて文字を描く"""
    for i, c in enumerate(text):
        draw.text((x + pitch * i, y), c, font=font, fill=fill)


def make_layout_image(layout: CardLayout) -> Image.Image:
    image = Image.new("RGB", (mm(CARD_WIDTH_MM), mm(CARD_HEIGHT_MM)), WHITE)
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT_PATH, mm(2.8))

    # はがきの外枠（確認用）
    draw.rectangle([0, 0, image.width - 1, image.height - 1],
                   outline=BORDER_GRAY, width=1)

    # 郵便はがき
    spaced_text(draw, mm(44.0), mm(5.4), "郵便はがき", font,
                pitch=mm(6.0), fill=RED)

    # 宛先の郵便番号枠
    for left, width, line in ZIP_FRAMES:
        draw.rectangle(
            [mm(left), mm(ZIP_TOP_MM), mm(left + width), mm(ZIP_TOP_MM + ZIP_HEIGHT_MM)],
            outline=RED, width=max(1, mm(line)))
    # 3桁と4桁の間のハイフン
    hyphen_y = mm(ZIP_TOP_MM + ZIP_HEIGHT_MM / 2)
    draw.line([(mm(58.0 + 6.6), hyphen_y), (mm(65.8), hyphen_y)],
              fill=RED, width=mm(0.3))

    # 料額印面（切手部分。確認用に枠だけ描く）
    if layout.stamp_box_mm:
        x0, y0, x1, y1 = layout.stamp_box_mm
        draw.rectangle([mm(x0), mm(y0), mm(x1), mm(y1)],
                       outline=STAMP_BLUE, width=mm(0.5))
        label_font = ImageFont.truetype(FONT_PATH, mm(2.4))
        label = "料額印面"
        text_w = draw.textlength(label, font=label_font)
        draw.text((mm((x0 + x1) / 2) - text_w / 2, mm((y0 + y1) / 2 - 1.2)),
                  label, font=label_font, fill=STAMP_BLUE)

    # 年賀
    if layout.nenga_label_mm:
        x, y = layout.nenga_label_mm
        spaced_text(draw, mm(x), mm(y), "年賀", font, pitch=mm(3.8), fill=RED)

    # 差出人郵便番号枠（破線）
    top = layout.owner_zip_top_mm
    for left in OWNER_ZIP_LEFTS:
        left += layout.owner_zip_x_offset_mm
        dashed_rect(
            draw,
            (mm(left), mm(top), mm(left + OWNER_ZIP_WIDTH_MM), mm(top + OWNER_ZIP_HEIGHT_MM)),
            dash=mm(0.8), gap=mm(0.5), width=mm(0.2), fill=RED)

    return image


if __name__ == "__main__":
    for layout in CARD_LAYOUTS:
        path = os.path.join(ROOT_DIR, layout.filename)
        make_layout_image(layout).save(path, optimize=True)
        print(f"作成しました: {path}")
