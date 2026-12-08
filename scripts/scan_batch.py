"""批量扫描：中央「击败/击倒/灭队」横幅 + 左下状态栏，单文件一遍过。

每个命中帧存一张证据图（上=横幅带，下=底栏，用来判断是否观战）。
只对横幅那半张做 OCR，避免底栏「查看淘汰详情」这类字误触发。

用法：python scan_batch.py <视频路径> <tag> [fps]
产物：proj/render_tmp/<tag>/banner.txt、hits/<时间>.jpg
"""
import asyncio
import io
import os
import re
import subprocess
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import imageio_ffmpeg  # noqa: E402
from PIL import Image  # noqa: E402
from winsdk.windows.graphics.imaging import BitmapDecoder  # noqa: E402
from winsdk.windows.media.ocr import OcrEngine  # noqa: E402
from winsdk.windows.storage.streams import DataWriter, InMemoryRandomAccessStream  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
ENG = OcrEngine.try_create_from_user_profile_languages()
KW = ("击败", "击倒", "灭队")
BX, BY, BW, BH = 0.30, 0.630, 0.40, 0.165
TY, TH = 0.935, 0.065
OUTW = 1400


async def ocr_bytes(data):
    s = InMemoryRandomAccessStream()
    w = DataWriter(s.get_output_stream_at(0))
    w.write_bytes(data)
    await w.store_async()
    await w.flush_async()
    s.seek(0)
    dec = await BitmapDecoder.create_async(s)
    bmp = await dec.get_software_bitmap_async()
    return await ENG.recognize_async(bmp)


def probe_size(src):
    p = subprocess.run([FF, "-hide_banner", "-i", src], capture_output=True, timeout=240)
    txt = p.stderr.decode("utf-8", "ignore")
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", txt)
    return (int(m.group(1)), int(m.group(2))) if m else (1920, 1080)


def even(v):
    return max(int(v) // 2 * 2, 2)


def main():
    src, tag = sys.argv[1], sys.argv[2]
    fps = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5
    sw, sh = probe_size(src)
    tmp = os.path.join(WS, "proj", "render_tmp", tag)
    hits = os.path.join(tmp, "hits")
    os.makedirs(hits, exist_ok=True)
    for f in os.listdir(hits):
        os.remove(os.path.join(hits, f))
    bw, bh = even(sw * BW), even(sh * BH)
    tw, th = even(sw * 1.0), even(sh * TH)
    fc = (f"[0:v]fps={fps},split=2[a][c];"
          f"[a]crop={bw}:{bh}:{even(sw*BX)}:{even(sh*BY)},scale={OUTW}:-1[bb];"
          f"[c]crop={tw}:{th}:0:{even(sh*TY)},scale={OUTW}:-1[bt];"
          f"[bb][bt]vstack")
    subprocess.run([FF, "-hide_banner", "-v", "error", "-i", src,
                    "-filter_complex", fc, "-q:v", "2",
                    os.path.join(hits, "f_%05d.jpg")], capture_output=True)
    files = sorted(f for f in os.listdir(hits) if f.startswith("f_"))
    print(f"[{tag}] {sw}x{sh} {len(files)} frames fps={fps}", flush=True)
    banner_h = max(8, round(OUTW * bh / bw))
    rec, last = [], ""
    for i, n in enumerate(files):
        p = os.path.join(hits, n)
        t = i / fps
        try:
            im = Image.open(p)
            top = im.crop((0, 0, im.width, banner_h)).convert("RGB")
            b = io.BytesIO()
            top.save(b, "PNG")
            res = asyncio.run(ocr_bytes(b.getvalue()))
        except Exception:
            im.close()
            os.remove(p)
            continue
        im.close()
        txt = " ".join(re.sub(r"\s+", "", ln.text) for ln in res.lines if ln.text.strip())
        key = txt[:40]
        if any(k in txt for k in KW) and key != last:
            rec.append((round(t, 2), txt))
            last = key
            os.replace(p, os.path.join(hits, f"hit_{t:08.2f}.jpg"))
        else:
            os.remove(p)
        if i and i % 1000 == 0:
            print(f"[{tag}] {i}/{len(files)} hits={len(rec)}", flush=True)
    with open(os.path.join(tmp, "banner.txt"), "w", encoding="utf-8") as f:
        for t, txt in rec:
            f.write(f"{t:9.2f}\t{txt[:90]}\n")
    print(f"done {tag}: {len(files)} frames, {len(rec)} hits", flush=True)


if __name__ == "__main__":
    main()
