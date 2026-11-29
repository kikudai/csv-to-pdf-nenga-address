"""
年賀状レイアウト確認用の背景画像（layout_nenga.png）を作成する。

はがき（100mm × 148mm）に、郵便番号枠・差出人郵便番号枠・「郵便はがき」「年賀」の表示を描く。
郵便番号枠の位置・大きさは、日本郵便の郵便番号枠の規格に合わせている。

使い方:
    python scripts/make_layout_image.py
"""
import os

from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_PATH = os.path.join(ROOT_DIR, "fonts", "IPAexfont", "ipaexg.ttf")
OUTPUT_PATH = os.path.join(ROOT_DIR, "layout_nenga.png")

# 1mm あたりのピクセル数
PX_PER_MM = 8
# はがきの大きさ（mm）
CARD_WIDTH_MM = 100
CARD_HEIGHT_MM = 148

RED = (220, 50, 47)
BORDER_GRAY = (200, 200, 200)
WHITE = (255, 255, 255)

# 郵便番号枠（左端x, 幅）mm、上端・高さ mm
ZIP_FRAMES = [(44.0, 5.7), (51.0, 5.7), (58.0, 5.7),
              (65.8, 5.4), (72.6, 5.4), (79.4, 5.4), (86.2, 5.4)]
ZIP_TOP_MM = 12.0
ZIP_HEIGHT_MM = 8.0

# 差出人郵便番号枠（左端x）mm、幅・上端・高さ mm
OWNER_ZIP_LEFTS = [5.6, 9.6, 13.6, 18.7, 22.7, 26.7, 30.7]
OWNER_ZIP_WIDTH_MM = 4.0
OWNER_ZIP_TOP_MM = 122.2
OWNER_ZIP_HEIGHT_MM = 6.6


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


def make_layout_image() -> Image.Image:
    image = Image.new("RGB", (mm(CARD_WIDTH_MM), mm(CARD_HEIGHT_MM)), WHITE)
    draw = ImageDraw.Draw(image)

    # はがきの外枠（確認用）
    draw.rectangle([0, 0, image.width - 1, image.height - 1],
                   outline=BORDER_GRAY, width=1)

    # 郵便はがき
    font_label = ImageFont.truetype(FONT_PATH, mm(2.8))
    spaced_text(draw, mm(44.0), mm(5.4), "郵便はがき", font_label,
                pitch=mm(6.0), fill=RED)

    # 郵便番号枠（上3桁は太線、下4桁は細線）
    for i, (left, width) in enumerate(ZIP_FRAMES):
        line = mm(0.6) if i < 3 else mm(0.3)
        draw.rectangle(
            [mm(left), mm(ZIP_TOP_MM), mm(left + width), mm(ZIP_TOP_MM + ZIP_HEIGHT_MM)],
            outline=RED, width=line)
    # 3桁と4桁の間のハイフン
    hyphen_y = mm(ZIP_TOP_MM + ZIP_HEIGHT_MM / 2)
    draw.line([(mm(58.0 + 5.7), hyphen_y), (mm(65.8), hyphen_y)],
              fill=RED, width=mm(0.3))

    # 年賀
    font_nenga = ImageFont.truetype(FONT_PATH, mm(2.8))
    spaced_text(draw, mm(15.5), mm(53.2), "年賀", font_nenga,
                pitch=mm(3.8), fill=RED)

    # 差出人郵便番号枠（破線）
    for left in OWNER_ZIP_LEFTS:
        dashed_rect(
            draw,
            (mm(left), mm(OWNER_ZIP_TOP_MM),
             mm(left + OWNER_ZIP_WIDTH_MM), mm(OWNER_ZIP_TOP_MM + OWNER_ZIP_HEIGHT_MM)),
            dash=mm(0.8), gap=mm(0.5), width=mm(0.2), fill=RED)

    return image


if __name__ == "__main__":
    make_layout_image().save(OUTPUT_PATH, optimize=True)
    print(f"作成しました: {OUTPUT_PATH}")
