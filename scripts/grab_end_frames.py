"""给候选段抽一帧「出点画面」，用来判这段是不是结束在非战斗界面（地图/背包/舔包/结算）。

用法：python grab_end_frames.py <summary.txt> <输出目录>
产出：<out>/<序号>_<tag>_<t>.jpg（480 宽），以及 index.tsv
"""
import os
import re
import subprocess
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import imageio_ffmpeg  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
SRC = {
    "s1201142823": r"E:\直播伴侣\直播回放录制\2026-12-01-14-28-23.mp4",
    "s1202201948": r"E:\直播伴侣\直播回放录制\2026-12-02-20-19-48.mp4",
    "s1203141621": r"E:\直播伴侣\直播回放录制\2026-12-03-14-16-21.mp4",
    "s1207173316": r"E:\直播伴侣\直播回放录制\2026-12-07-17-33-16.mp4",
    "s1207193829": r"E:\直播伴侣\直播回放录制\2026-12-07-19-38-29.mp4",
    "s1207215526": r"E:\直播伴侣\直播回放录制\2026-12-07-21-55-26.mp4",
    "s1207222718": r"E:\直播伴侣\直播回放录制\2026-12-07-22-27-18.mp4",
}


def main():
    summ, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    pat = re.compile(r"^#(\d+)\s+\[(s\d+)\]\s+([\d.]+)-\s*([\d.]+)")
    rows = []
    for line in open(summ, encoding="utf-8"):
        m = pat.match(line)
        if m:
            rows.append((int(m.group(1)), m.group(2), float(m.group(3)), float(m.group(4))))
    print(f"候选 {len(rows)} 个")
    idx = []
    for i, tag, t0, t1 in rows:
        src = SRC.get(tag)
        if not src:
            continue
        for label, t in (("in", max(0.0, t0 - 3.5)), ("out", t1 + 1.0)):
            p = os.path.join(out, f"{i:03d}_{label}_{tag}_{t:08.2f}.jpg")
            if os.path.exists(p):
                continue
            subprocess.run([FF, "-hide_banner", "-v", "error", "-ss", f"{t:.2f}", "-i", src,
                            "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "3", p],
                           capture_output=True)
        idx.append(f"{i}\t{tag}\t{t0}\t{t1}")
    open(os.path.join(out, "index.tsv"), "w", encoding="utf-8").write("\n".join(idx) + "\n")
    print("done", len(idx))


if __name__ == "__main__":
    main()
