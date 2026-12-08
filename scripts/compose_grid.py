"""把候选帧拼成带编号的网格图，方便一眼看出哪些是地图/背包/结算这类非战斗画面。

用法：python compose_grid.py <out.jpg> <cols> <rows> <cellw> <文件...>
文件名里的前 3 位数字会画在每格左上角。
"""
import os
import re
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, "bin", "py"))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

FONT = "C:/Windows/Fonts/arialbd.ttf"


def main():
    out, cols, rows, cw = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    files = sys.argv[5:]
    ch = cw * 9 // 16
    canvas = Image.new("RGB", (cols * cw, rows * ch), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(FONT, 22)
    except Exception:
        font = ImageFont.load_default()
    for i, f in enumerate(files[: cols * rows]):
        im = Image.open(f).convert("RGB").resize((cw, ch))
        x, y = (i % cols) * cw, (i // cols) * ch
        canvas.paste(im, (x, y))
        m = re.match(r"(\d{3})_", os.path.basename(f))
        label = m.group(1) if m else str(i)
        draw.rectangle([x, y, x + 46, y + 26], fill=(0, 0, 0))
        draw.text((x + 4, y + 2), label, fill=(255, 255, 0), font=font)
    canvas.save(out, quality=88)
    print(out, canvas.size)


if __name__ == "__main__":
    main()
