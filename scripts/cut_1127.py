"""2026-11-27 击杀剪辑 —— 3 段，1.1x，2560x1440 原分辨率，不留白边，无特效。

1  21:01  170.20-175.50  击败 F430 + 灭队
2  21:01  269.60-274.50  击败 艾克重来吗 + 灭队
3  22:16  289.00-300.10  击败 Dyc0a -> 击倒合肥高手 -> 击败月明松雪 + 灭队
"""
import json
import os
import subprocess
import sys

WS = os.environ.get("DELTA_CUT_WORKSPACE") or os.getcwd()
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import imageio_ffmpeg  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
OUT_DIR = os.environ.get("DELTA_CUT_OUT") or os.path.join(WS, "output")
TMP = os.path.join(WS, "proj", "render_tmp", "k1127")
W, H, FPS = 2560, 1440, 60
CRF = "20"
AF = 48000
SPEED = 1.1

SRC_DIR = os.environ.get("DELTA_CUT_SRC") or r"E:\nvidia缓存视频\即时回放\Delta Force"
SRC = {
    "a": os.path.join(SRC_DIR, "Delta Force 2026.11.27 - 21.01.31.05.DVR.mp4"),
    "b": os.path.join(SRC_DIR, "Delta Force 2026.11.27 - 22.16.38.06.DVR.mp4"),
}
SHOTS = [
    ("a", 170.20, 175.50, "击败 F430 + 灭队"),
    ("a", 269.60, 274.50, "击败 艾克重来吗 + 灭队"),
    ("b", 285.00, 300.10, "击败 Dyc0a -> 击倒合肥高手 -> 击败月明松雪 + 灭队"),
]
OUT_NAME = "三角洲_击杀剪辑_20261127_v2.mp4"


def run(args, timeout=1800):
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def probe(path):
    _, _, err = run([FF, "-hide_banner", "-i", path])
    for line in err.splitlines():
        s = line.strip()
        if s.startswith("Duration:"):
            t = s.split("Duration:")[1].split(",")[0].strip()
            h, m, sec = t.split(":")
            return int(h) * 3600 + int(m) * 60 + float(sec)
    return 0.0


def main():
    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    parts, plan = [], []
    for i, (key, a, b, note) in enumerate(SHOTS, start=1):
        dur = probe(SRC[key])
        b2 = min(b, dur - 0.05)
        out = os.path.join(TMP, f"s{i:02d}.mp4")
        vf = f"setpts=PTS/{SPEED},fps={FPS},scale={W}:{H},setsar=1"
        rc, _, err = run([FF, "-hide_banner", "-y", "-ss", f"{a:.3f}", "-to", f"{b2:.3f}",
                          "-i", SRC[key], "-vf", vf, "-af", f"atempo={SPEED},aresample={AF}",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF,
                          "-pix_fmt", "yuv420p", "-r", str(FPS),
                          "-c:a", "aac", "-b:a", "192k", "-ar", str(AF), "-ac", "2", out])
        if rc != 0:
            print("SHOT FAIL", key, a, err[-300:], flush=True)
            continue
        parts.append(out)
        plan.append({"i": i, "src": key, "in": round(a, 2), "out": round(b2, 2),
                     "speed": SPEED, "out_dur": round((b2 - a) / SPEED, 2), "note": note})
        print(f"  {i:02d} {key} {a:>7.2f}-{b2:>7.2f} 1.1x -> {(b2 - a) / SPEED:5.2f}s  {note}",
              flush=True)

    lst = os.path.join(TMP, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p in parts:
            f.write("file '%s'\n" % p.replace("\\", "/"))
    joined = os.path.join(TMP, "joined.mp4")
    rc, _, err = run([FF, "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                      "-c", "copy", joined])
    if rc != 0:
        print("CONCAT FAIL", err[-400:], flush=True)
        return 1
    total = probe(joined)
    final = os.path.join(OUT_DIR, OUT_NAME)
    fade = 0.45
    fc = (f"[0:a]highpass=f=90,afftdn=nf=-25,"
          f"afade=t=out:st={max(total - fade, 0):.2f}:d={fade}[a];"
          f"[0:v]fade=t=out:st={max(total - fade, 0):.2f}:d={fade}[v]")
    rc, _, err = run([FF, "-hide_banner", "-y", "-i", joined, "-filter_complex", fc,
                      "-map", "[v]", "-map", "[a]",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF,
                      "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                      "-shortest", "-movflags", "+faststart", final])
    if rc != 0:
        print("MIX FAIL", err[-500:], flush=True)
        return 1
    print(f"\n成片: {final}  {os.path.getsize(final) / 1048576:.1f} MB  {probe(final):.2f}s", flush=True)
    json.dump(plan, open(final.replace(".mp4", "_plan.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
