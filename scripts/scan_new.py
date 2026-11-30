"""扫描素材：OCR 找击杀横幅 + 音频能量找战斗段。

用法：
    python scan_new.py <tag> <视频1> [视频2 ...] [选项]

选项：
    --jobs N      并行进程数（默认 min(4, cpu//4)）；每个文件一个进程
    --engine E    fps（默认，6fps 逐帧，回收率高）| keyframe（解码器跳帧，约 3 倍提速但**会漏**）
    --force       忽略缓存，强制重扫

为什么默认 fps 而不是 keyframe：
    实测同一段素材，6fps 抽帧命中 19 帧横幅，2fps 与 keyframe(4/s) 命中 0 帧。
    OCR 对这段小字本身就不稳定，采样率一低就整段漏掉，所以速度优先时应当**并行**而不是降采样。
    keyframe 只适合快速粗筛，结果要人工复核。

依赖：numpy、imageio-ffmpeg、winsdk
平台：**仅 Windows**（OCR 用 Windows.Media.Ocr）。其它平台会在 OCR 处失败，这是设计上的限制。

产物：<WS>/proj/render_tmp/<tag>/report.txt 与 kills.json
"""
import asyncio
import json
import multiprocessing as mp
import os
import re
import subprocess
import sys

WS = os.environ.get("DELTA_CUT_WORKSPACE") or os.getcwd()
for _p in (os.path.join(WS, "bin", "py"),):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

import imageio_ffmpeg  # noqa: E402
import numpy as np  # noqa: E402
from winsdk.windows.graphics.imaging import BitmapDecoder  # noqa: E402
from winsdk.windows.media.ocr import OcrEngine  # noqa: E402
from winsdk.windows.storage import FileAccessMode, StorageFile  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
SCAN_FPS = 6
CROP = "crop=iw*0.60:ih*0.15:iw*0.20:ih*0.66"
KEYWORDS = ["灭队", "击败", "击倒", "淘汰", "击杀", "干掉", "处决", "重创"]
SR = 16000
WIN = 0.5


# ---------- ffmpeg 探测 ----------
def probe_duration(src):
    p = subprocess.run([FF, "-hide_banner", "-i", src], capture_output=True)
    for line in p.stderr.decode("utf-8", "replace").splitlines():
        s = line.strip()
        if s.startswith("Duration:"):
            t = s.split("Duration:")[1].split(",")[0].strip()
            h, m, sec = t.split(":")
            return int(h) * 3600 + int(m) * 60 + float(sec)
    return 0.0


def probe_keyframe_interval(src, sample=30.0):
    dur = min(sample, probe_duration(src) or sample)
    p = subprocess.run(
        [FF, "-hide_banner", "-skip_frame", "nokey", "-t", f"{dur:.1f}", "-i", src,
         "-vf", "showinfo", "-f", "null", "-"], capture_output=True)
    times = [float(t) for t in re.findall(r"pts_time:([0-9.]+)", p.stderr.decode("utf-8", "replace"))]
    if len(times) < 2:
        return None
    return (times[-1] - times[0]) / max(len(times) - 1, 1)


# ---------- OCR ----------
async def ocr_text(path, engine):
    # Windows.Storage 只接受绝对的反斜杠路径；正斜杠会抛异常
    path = os.path.abspath(os.path.normpath(path))
    f = await StorageFile.get_file_from_path_async(path)
    stream = await f.open_async(FileAccessMode.READ)
    decoder = await BitmapDecoder.create_async(stream)
    bmp = await decoder.get_software_bitmap_async()
    result = await engine.recognize_async(bmp)
    return result.text or ""


def extract_frames(src, d, engine):
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        try:
            os.remove(os.path.join(d, f))
        except OSError:
            pass
    pattern = os.path.join(d, "f_%05d.jpg")
    if engine == "keyframe":
        cmd = [FF, "-hide_banner", "-y", "-skip_frame", "nokey", "-i", src,
               "-vf", CROP, "-fps_mode", "vfr", "-q:v", "2", pattern]
        step = 0.25
    else:
        cmd = [FF, "-hide_banner", "-y", "-i", src,
               "-vf", f"fps={SCAN_FPS},{CROP}", "-q:v", "2", pattern]
        step = 1.0 / SCAN_FPS
    subprocess.run(cmd, capture_output=True)
    names = sorted(f for f in os.listdir(d) if f.startswith("f_"))
    return [(n, i * step) for i, n in enumerate(names)]


async def scan_clip(src, d, engine):
    frames = extract_frames(src, d, engine)
    eng = OcrEngine.try_create_from_user_profile_languages()
    if eng is None:
        raise RuntimeError("Windows OCR 引擎不可用（Windows.Media.Ocr 仅在 Windows 上可用）")
    hits = []
    failed = 0
    for i, (name, t) in enumerate(frames):
        try:
            txt = await ocr_text(os.path.join(d, name), eng)
        except Exception as e:
            failed += 1
            if failed == 1:
                print(f"  [警告] OCR 失败示例: {type(e).__name__}: {e}", flush=True)
            continue
        flat = re.sub(r"\s+", "", txt)
        for kw in KEYWORDS:
            if kw in flat:
                hits.append({"t": round(t, 2), "kw": kw, "text": flat[:100]})
                break
        if i and i % 900 == 0:
            print(f"  [{os.path.basename(d)}] {i}/{len(frames)} 命中 {len(hits)}", flush=True)

    events = []
    for h in hits:
        if events and h["t"] - events[-1]["end"] <= 2.0:
            events[-1]["end"] = h["t"]
            events[-1]["kws"].add(h["kw"])
            if len(h["text"]) > len(events[-1]["text"]):
                events[-1]["text"] = h["text"]
        else:
            events.append({"start": h["t"], "end": h["t"], "kws": {h["kw"]}, "text": h["text"]})
    if failed:
        print(f"  [警告] 共 {failed}/{len(frames)} 帧 OCR 失败", flush=True)
    return [{"start": round(e["start"], 2), "end": round(e["end"], 2),
             "kws": sorted(e["kws"]), "text": e["text"]} for e in events], len(frames)


# ---------- 音频 ----------
def audio_hot(src, wav):
    subprocess.run([FF, "-hide_banner", "-y", "-i", src, "-vn", "-ac", "1", "-ar", str(SR),
                    "-f", "wav", wav], capture_output=True)
    try:
        import wave
        with wave.open(wav, "rb") as w:
            raw = w.readframes(w.getnframes())
    except Exception:
        return []
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    n = int(SR * WIN)
    m = len(a) // n
    if m < 2:
        return []
    rms = np.sqrt((a[: m * n].reshape(m, n) ** 2).mean(axis=1))
    hi = float(np.percentile(rms, 98)) or 1.0
    score = np.clip(rms / hi * 100.0, 0, 100)
    t = np.arange(len(score)) * WIN
    hot = score > 60
    segs, cur = [], None
    for k, flag in enumerate(hot):
        if flag:
            cur = [t[k], t[k]] if cur is None else [cur[0], t[k]]
        elif cur is not None and t[k] - cur[1] > 1.5:
            segs.append(cur)
            cur = None
    if cur is not None:
        segs.append(cur)
    return [{"start": round(a0, 1), "end": round(b0, 1),
             "peak": round(float(score[(t >= a0) & (t <= b0)].max()), 0)}
            for a0, b0 in segs if b0 - a0 >= 1.0]


# ---------- 单文件（可并行） ----------
def process_one(task):
    idx, src, tag, engine = task
    tmp = os.path.join(WS, "proj", "render_tmp", tag)
    d = os.path.join(tmp, f"c{idx}")
    name = os.path.basename(src)
    events, n = asyncio.run(scan_clip(src, d, engine))
    hot = audio_hot(src, os.path.join(tmp, f"a{idx}.wav"))
    return {"name": name, "frames": n, "ocr": events, "audio_hot": hot, "engine": engine}


def main():
    # Windows 控制台默认 GBK，中文/被 OCR 认错的字符会直接抛 UnicodeEncodeError
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    argv = sys.argv[1:]
    jobs = None
    engine = "fps"
    force = "--force" in argv
    argv = [a for a in argv if a != "--force"]
    if "--jobs" in argv:
        i = argv.index("--jobs"); jobs = int(argv[i + 1]); del argv[i:i + 2]
    if "--engine" in argv:
        i = argv.index("--engine"); engine = argv[i + 1]; del argv[i:i + 2]
    if not argv:
        print(__doc__); return 2

    tag, srcs = argv[0], [a for a in argv[1:] if os.path.exists(a)]
    missing = [a for a in argv[1:] if not os.path.exists(a)]
    if not srcs:
        print("没有可读的输入文件"); return 2

    tmp = os.path.join(WS, "proj", "render_tmp", tag)
    os.makedirs(tmp, exist_ok=True)
    cache_path = os.path.join(tmp, "kills.json")

    # 缓存：同一批文件（路径+大小+mtime）命中就直接复用
    sig = {s: [os.path.getsize(s), int(os.path.getmtime(s))] for s in srcs}
    if not force and os.path.exists(cache_path):
        try:
            old = json.load(open(cache_path, encoding="utf-8"))
            if old.get("_signature") == sig and old.get("_engine") == engine:
                print(f"命中缓存：{cache_path}（--force 可强制重扫）")
                print_report(old, missing, tmp)
                return 0
        except Exception:
            pass

    if jobs is None:
        jobs = max(1, min(4, (os.cpu_count() or 4) // 4))
    print(f"并行进程数: {jobs}，引擎: {engine}，文件数: {len(srcs)}", flush=True)

    tasks = [(i, s, tag, engine) for i, s in enumerate(srcs)]
    results = []
    if jobs == 1 or len(tasks) == 1:
        for t in tasks:
            print(f"处理 {os.path.basename(t[1])} …", flush=True)
            results.append(process_one(t))
    else:
        with mp.get_context("spawn").Pool(processes=jobs) as pool:
            for r in pool.imap_unordered(process_one, tasks):
                print(f"完成 {r['name']}（{len(r['ocr'])} 个事件）", flush=True)
                results.append(r)

    results.sort(key=lambda r: r["name"])
    data = {"_signature": sig, "_engine": engine}
    for r in results:
        data[r["name"]] = {"ocr": r["ocr"], "audio_hot": r["audio_hot"],
                           "engine": r["engine"], "frames": r["frames"]}
    json.dump(data, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print_report(data, missing, tmp)
    return 0


def print_report(data, missing, tmp):
    lines = []
    for name, v in data.items():
        if name.startswith("_"):
            continue
        lines.append(f"\n=== {name}  ({v['frames']} 帧, engine={v['engine']}) ===")
        lines.append(f"  击杀/横幅事件 {len(v['ocr'])} 个:")
        for e in v["ocr"]:
            lines.append(f"    {e['start']:>7.2f}s ~ {e['end']:>7.2f}s  {e['kws']}  {e['text'][:60]}")
        lines.append(f"  音频高能段 {len(v['audio_hot'])} 个 (>60):")
        for h in v["audio_hot"]:
            lines.append(f"    {h['start']:>7.1f}s ~ {h['end']:>7.1f}s  峰值 {h['peak']:.0f}")
    if missing:
        lines.append("\n缺失（跳过）: " + ", ".join(os.path.basename(m) for m in missing))
    text = "\n".join(lines)
    with open(os.path.join(tmp, "report.txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text, flush=True)


if __name__ == "__main__":
    sys.exit(main())
