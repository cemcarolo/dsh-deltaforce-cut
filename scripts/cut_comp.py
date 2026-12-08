"""通用集锦渲染：读 plan.json（[{src,in,out,note}]），逐段 1.1x + concat + 结尾淡出。

用法：python cut_comp.py <plan.json> <输出名> [宽] [高]
"""
import json
import os
import subprocess
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import imageio_ffmpeg  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
OUT_DIR = r"E:\deepseek的专属文件夹\03_成品"
FPS = 60
CRF = "20"
AF = 48000
SPEED = 1.1


def run(args, timeout=3600):
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def probe(path):
    _, _, err = run([FF, "-hide_banner", "-i", path], timeout=600)
    for line in err.splitlines():
        s = line.strip()
        if s.startswith("Duration:"):
            t = s.split("Duration:")[1].split(",")[0].strip()
            h, m, sec = t.split(":")
            return int(h) * 3600 + int(m) * 60 + float(sec)
    return 0.0


def main():
    plan_path, out_name = sys.argv[1], sys.argv[2]
    W = int(sys.argv[3]) if len(sys.argv) > 3 else 1920
    H = int(sys.argv[4]) if len(sys.argv) > 4 else 1080
    shots = json.load(open(plan_path, encoding="utf-8"))
    tmp = os.path.join(WS, "proj", "render_tmp", "cmp_" + os.path.splitext(out_name)[0][-12:])
    os.makedirs(tmp, exist_ok=True)
    parts, plan = [], []
    for i, sh in enumerate(shots, start=1):
        src, a, b = sh["src"], float(sh["in"]), float(sh["out"])
        dur = probe(src)
        b = min(b, dur - 0.05) if dur else b
        if b - a < 1.0:
            print(f"  skip {i} ({b-a:.2f}s too short)", flush=True)
            continue
        out = os.path.join(tmp, f"s{i:02d}.mp4")
        vf = f"setpts=PTS/{SPEED},fps={FPS},scale={W}:{H}:flags=lanczos,setsar=1"
        rc, _, err = run([FF, "-hide_banner", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}",
                          "-i", src, "-vf", vf, "-af", f"atempo={SPEED},aresample={AF}",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF,
                          "-pix_fmt", "yuv420p", "-r", str(FPS),
                          "-c:a", "aac", "-b:a", "192k", "-ar", str(AF), "-ac", "2", out])
        if rc != 0:
            print(f"  FAIL {i} {os.path.basename(src)} {a:.1f}: {err[-200:]}", flush=True)
            continue
        parts.append(out)
        plan.append({"i": i, "src": os.path.basename(src), "in": round(a, 2), "out": round(b, 2),
                     "out_dur": round((b - a) / SPEED, 2), "note": sh.get("note", "")})
        print(f"  {i:02d} {a:8.2f}-{b:8.2f} -> {(b-a)/SPEED:5.2f}s  {sh.get('note','')}", flush=True)
    if not parts:
        print("没有可渲染段", flush=True)
        return 1
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p in parts:
            f.write("file '%s'\n" % p.replace("\\", "/"))
    joined = os.path.join(tmp, "joined.mp4")
    rc, _, err = run([FF, "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                      "-c", "copy", joined])
    if rc != 0:
        print("CONCAT FAIL", err[-400:], flush=True)
        return 1
    total = probe(joined)
    fade = 0.45
    fc = (f"[0:a]highpass=f=90,afftdn=nf=-25,"
          f"afade=t=out:st={max(total-fade,0):.2f}:d={fade}[a];"
          f"[0:v]fade=t=out:st={max(total-fade,0):.2f}:d={fade}[v]")
    local = os.path.join(tmp, out_name)
    rc, _, err = run([FF, "-hide_banner", "-y", "-i", joined, "-filter_complex", fc,
                      "-map", "[v]", "-map", "[a]",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", CRF,
                      "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                      "-shortest", "-movflags", "+faststart", local])
    if rc != 0:
        print("MIX FAIL", err[-400:], flush=True)
        return 1
    print(f"\n成片: {local}  {os.path.getsize(local)/1048576:.1f} MB  {probe(local):.2f}s",
          flush=True)
    json.dump(plan, open(local.replace(".mp4", "_plan.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    os.makedirs(OUT_DIR, exist_ok=True)
    dst = os.path.join(OUT_DIR, out_name)
    import shutil
    shutil.copyfile(local, dst)
    shutil.copyfile(local.replace(".mp4", "_plan.json"), dst.replace(".mp4", "_plan.json"))
    print(f"已入库: {dst}", flush=True)

    # 交付清单表（硬规则）：<成片>_清单.md / _清单.csv 跟着成片走
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import csv as _csv

        import make_table
        md, rows, head = make_table.build(local.replace(".mp4", "_plan.json"), local)
        md_local = local.replace(".mp4", "_清单.md")
        csv_local = local.replace(".mp4", "_清单.csv")
        open(md_local, "w", encoding="utf-8").write(md + "\n")
        with open(csv_local, "w", encoding="utf-8-sig", newline="") as f:
            _csv.writer(f).writerows(rows)
        shutil.copyfile(md_local, dst.replace(".mp4", "_清单.md"))
        shutil.copyfile(csv_local, dst.replace(".mp4", "_清单.csv"))
        print("\n" + head, flush=True)
        print(md, flush=True)
    except Exception as e:  # 表没出来不能阻断出片，但必须喊一声
        print(f"清单表生成失败，交付前手跑 make_table.py: {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
