"""通用抽帧拼图：python sheet.py <视频> <输出.png> <t1,t2,...> [宽]"""
import os
import subprocess
import sys

WS = os.environ.get("DELTA_CUT_WORKSPACE") or os.getcwd()
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import imageio_ffmpeg  # noqa: E402
from PIL import Image  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
TMP = os.path.join(WS, "proj", "render_tmp", "sheet")


def main():
    src, out = sys.argv[1], sys.argv[2]
    times = [float(x) for x in sys.argv[3].split(",") if x.strip()]
    width = int(sys.argv[4]) if len(sys.argv) > 4 else 900
    os.makedirs(TMP, exist_ok=True)
    tiles = []
    for t in times:
        p = os.path.join(TMP, f"t{t:.2f}.png")
        subprocess.run([FF, "-hide_banner", "-y", "-ss", f"{t:.2f}", "-i", src,
                        "-frames:v", "1", p], capture_output=True)
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB")
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
        tiles.append((t, im))
    if not tiles:
        print("no frames")
        return
    gap = 5
    canvas = Image.new("RGB", (width, sum(t.height for _, t in tiles) + gap * (len(tiles) - 1)),
                       (16, 16, 16))
    y = 0
    for _, im in tiles:
        canvas.paste(im, (0, y))
        y += im.height + gap
    canvas.save(out)
    print(f"saved {out} ({canvas.width}x{canvas.height})")
    print("顺序: " + ", ".join(f"{t:.2f}s" for t, _ in tiles))


if __name__ == "__main__":
    main()
