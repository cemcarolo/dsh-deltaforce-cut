"""把指定时间点的 HUD 区域裁出来竖着拼成一张图，用来肉眼确认击杀提示。

用法：python hud_strip.py <clip_index> <out.png> <t1,t2,...>
clip_index: 0 -> 15.51.59, 1 -> 21.52.06, 2 -> 22.15.13
"""
import os
import subprocess
import sys

WS = os.environ.get("DELTA_CUT_WORKSPACE") or os.getcwd()
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import imageio_ffmpeg  # noqa: E402
from PIL import Image  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
TMP = os.path.join(WS, "proj", "render_tmp", "hud1126")
SRC_DIR = os.environ.get("DELTA_CUT_SRC") or r"E:\nvidia缓存视频\即时回放\Delta Force"
NAMES = [
    "Delta Force 2026.11.26 - 15.51.59.02.DVR.mp4",
    "Delta Force 2026.11.26 - 21.52.06.05.DVR.mp4",
    "Delta Force 2026.11.26 - 22.15.13.06.DVR.mp4",
]


def grab(src, t, out):
    subprocess.run([FF, "-hide_banner", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1",
                    out], capture_output=True)


def main():
    arg1 = sys.argv[1]
    if os.path.exists(arg1):
        src = arg1
        idx = -1
    else:
        idx = int(arg1)
        src = os.path.join(SRC_DIR, NAMES[idx])
    out_path = sys.argv[2]
    times = [float(x) for x in sys.argv[3].split(",") if x.strip()]
    region = sys.argv[4] if len(sys.argv) > 4 else "bottom"
    target_w = int(sys.argv[5]) if len(sys.argv) > 5 else 1200
    os.makedirs(TMP, exist_ok=True)

    tiles = []
    for t in times:
        p = os.path.join(TMP, f"{idx}_{t:.2f}.png")
        grab(src, t, p)
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB")
        W, H = im.size
        if region == "bottom":
            box = (int(W * 0.18), int(H * 0.60), int(W * 0.82), int(H * 0.86))
        elif region == "feed":
            box = (int(W * 0.18), int(H * 0.62), int(W * 0.82), int(H * 0.78))
        else:
            box = (0, 0, W, H)
        tile = im.crop(box)
        ratio = target_w / tile.width
        tile = tile.resize((target_w, int(tile.height * ratio)), Image.LANCZOS)
        tiles.append((t, tile))
        print(f"  t={t:.1f}s tile={tile.size}")

    if not tiles:
        print("no tiles")
        return
    gap = 6
    total_h = sum(t.height for _, t in tiles) + gap * (len(tiles) - 1)
    canvas = Image.new("RGB", (tiles[0][1].width, total_h), (20, 20, 20))
    y = 0
    for t, tile in tiles:
        canvas.paste(tile, (0, y))
        y += tile.height + gap
    canvas.save(out_path)
    print(f"saved {out_path}  ({canvas.width}x{canvas.height})")
    print("顺序（从上到下）: " + ", ".join(f"{t:.1f}s" for t, _ in tiles))


if __name__ == "__main__":
    main()
