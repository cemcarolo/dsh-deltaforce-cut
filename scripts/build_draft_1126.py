"""把 2026-11-26 的击杀剪辑落成剪映草稿。

4 段、全部 1.1x、原分辨率 2560x1440、不留白边、无特效、无转场。
"""
import json
import os
import re
import subprocess
import sys
import time

from PIL import Image

WS = os.environ.get("DELTA_CUT_WORKSPACE") or os.getcwd()
sys.path.insert(0, os.path.join(WS, "bin", "py"))
sys.path.insert(0, os.path.join(WS, r"proj\pkg\fork\pyJianYingDraft-main"))

import imageio_ffmpeg  # noqa: E402
import pyJianYingDraft as draft  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
DFOLDER = os.environ.get("JIANYING_DRAFTS") or r"E:\剪映\JianyingPro Drafts"
USER_DATA = r"C:\Users\Administrator\AppData\Local\JianyingPro\User Data"
JY = os.environ.get("JY_INSTALL_DIR") or detect_jianying_dir()
NAME = "三角洲_击杀剪辑_20261126"
W, H, FPS = 2560, 1440, 60

SRC_DIR = os.environ.get("DELTA_CUT_SRC") or r"E:\nvidia缓存视频\即时回放\Delta Force"
SRC = {
    "d1": os.path.join(SRC_DIR, "Delta Force 2026.11.26 - 21.52.06.05.DVR.mp4"),
    "d2": os.path.join(SRC_DIR, "Delta Force 2026.11.26 - 22.15.13.06.DVR.mp4"),
}

# (key, 入点, 出点, 速度, 说明)
SHOTS = [
    ("d1", 242.00, 249.50, 1.1, "AWM 两枪，击败 还要离别"),
    ("d2", 205.50, 211.50, 1.1, "走廊遭遇，击败 感敏怪66 + 灭队"),
    ("d2", 221.00, 223.50, 1.1, "转角遭遇，开枪"),
    ("d2", 223.50, 227.00, 1.1, "爆头击倒 -> 补枪击败 木尊者"),
]



def detect_jianying_dir():
    """找剪映安装目录里版本号最大的那个（环境变量 JY_INSTALL_DIR 优先，已在上面处理）。"""
    root = os.environ.get("JIANYING_ROOT") or r"E:\剪映\JianyingPro"
    try:
        cands = [d for d in os.listdir(root)
                 if os.path.isdir(os.path.join(root, d)) and d[:1].isdigit()]
        if not cands:
            return root
        cands.sort(key=lambda v: [int(x) for x in re.findall(r"\d+", v)])
        return os.path.join(root, cands[-1])
    except OSError:
        return root


def duration_of(path):
    p = subprocess.run([FF, "-hide_banner", "-i", path], capture_output=True)
    for line in p.stderr.decode("utf-8", "replace").splitlines():
        s = line.strip()
        if s.startswith("Duration:"):
            t = s.split("Duration:")[1].split(",")[0].strip()
            h, m, sec = t.split(":")
            return int(h) * 3600 + int(m) * 60 + float(sec)
    return 0.0


def main():
    durs = {k: duration_of(v) for k, v in SRC.items()}
    for k, v in durs.items():
        print(f"  {k}: {v:.2f}s")

    codec = draft.JianyingDraftCryptoCodec(
        draft.DraftCryptoConfig(jy_install_dir=JY, validate_roundtrip=False))
    folder = draft.DraftFolder(DFOLDER, content_codec=codec, user_data_path=USER_DATA)
    script = folder.create_draft(NAME, W, H, fps=FPS, allow_replace=True)
    vref, = script.append_tracks([draft.TrackSpec(draft.TrackType.video, "main")])

    cursor = 0.0
    for i, (key, a, b, speed, note) in enumerate(SHOTS, start=1):
        b2 = min(b, durs[key] - 0.05)
        src_dur = b2 - a
        if src_dur <= 0.2:
            print("  跳过", key, a, b2)
            continue
        out_dur = src_dur / speed
        target = draft.trange_seconds(cursor, duration=out_dur)
        source = draft.trange_seconds(a, duration=src_dur)
        seg = draft.VideoSegment(SRC[key], target, source_timerange=source, speed=speed)
        script.add_segment(seg, vref)
        print(f"  {i:02d} {key} {a:>7.2f}-{b2:>7.2f} x{speed} -> {out_dur:.2f}s @ {cursor:.2f}s  {note}")
        cursor += out_dur + 0.002

    draft_path = os.path.join(DFOLDER, NAME)
    script.save_path = os.path.join(draft_path, "draft_content.json")
    script.save()

    content = json.load(open(script.save_path, encoding="utf-8"))
    content.setdefault("canvas_config", {}).update({"width": W, "height": H, "ratio": "16:9"})
    plaintext = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
    encoded = codec.encode(plaintext)
    with open(script.save_path, "wb") as f:
        f.write(encoded)

    meta_path = os.path.join(draft_path, "draft_meta_info.json")
    meta_text = open(meta_path, encoding="utf-8").read()
    meta_encoded = codec.encode(meta_text)
    with open(meta_path, "wb") as f:
        f.write(meta_encoded)

    now = int(time.time())
    with open(os.path.join(draft_path, "draft_settings"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(f"[General]\ndraft_create_time={now}\ndraft_last_edit_time={now}\n"
                "real_edit_seconds=0\nreal_edit_keys=0\n"
                "cloud_last_modify_platform=windows\ntimeline_use_zip_track=true\n")
    Image.new("RGB", (480, 270), (28, 34, 44)).save(os.path.join(draft_path, "draft_cover.jpg"),
                                                    quality=85)

    print(f"\n草稿: {draft_path}")
    print(f"总长: {cursor:.2f}s")
    for f in ("draft_content.json", "draft_meta_info.json", "draft_settings", "draft_cover.jpg"):
        p = os.path.join(draft_path, f)
        print(f"  {f}: {os.path.getsize(p) if os.path.exists(p) else 'MISSING'} bytes")


if __name__ == "__main__":
    main()
