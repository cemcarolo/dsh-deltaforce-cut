"""成片交付清单表：读 plan.json，输出固定 7 列
「# / 来源 / 类型 / 内容 / 入点 / 出点 / 时长」（Markdown + 可选 CSV）。

用法：
  python make_table.py <plan.json> [--video 成片.mp4] [--md 输出.md] [--csv 输出.csv] [--speed 1.1]

plan.json 每段：{"src": 源文件全路径, "in": 入点秒, "out": 出点秒, "note": "击败 张三 + 灭队"}
可选覆盖字段：type / text / label（不给就从 note 自动拆）。

note 里能自动拆的东西：
  类型词  击倒 / 击败 / 协助击败 / 灭队（→ 组合：击倒→击败、击败+灭队、击败×2+灭队）
  距离    "61米" / "61 米"  → 内容里写成「（61 米）」
  连杀    "（三杀）" / "(三杀)" → 类型记成 击败×3
"""
import csv
import json
import os
import re
import subprocess
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
SPEED_DEFAULT = 1.1

TYPE_WORDS = ("协助击败", "击倒", "击败", "灭队")
NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def norm(s):
    return (s or "").replace("　", " ").replace("\u200b", " ").strip()


def parse_note(note):
    """note -> (type, text)。拆不出来时退化为 (note, note)。"""
    s = norm(note)
    if not s:
        return "", ""

    dist = None
    m = re.search(r"(\d+)\s*米", s)
    if m:
        dist = int(m.group(1))
        s = (s[:m.start()] + " " + s[m.end():]).strip()

    multi = None
    m = re.search(r"[（(]\s*([一二三四五六七八九十]|\d+)\s*杀\s*[）)]", s)
    if m:
        g = m.group(1)
        multi = NUM.get(g) or (int(g) if g.isdigit() else None)
        s = (s[:m.start()] + " " + s[m.end():]).strip()

    pat = re.compile("|".join(TYPE_WORDS))
    marks = [(mm.start(), mm.end(), mm.group(0)) for mm in pat.finditer(s)]

    keep, wipe, events, last = [], False, [], 0
    for st, en, w in marks:
        keep.append(s[last:st])
        last = en
        if w == "灭队":
            wipe = True
            continue
        if events and events[-1][0] == w:
            events[-1][1] += 1
        else:
            events.append([w, 1])
    keep.append(s[last:])

    text = re.sub(r"\s+", " ", "".join(keep)).strip()
    text = re.sub(r"^[\s+\-→>、,，。！!；;：:·]+|[\s+\-→>、,，。！!；;：:·]+$", "", text).strip()
    text = text.replace("→", "→").replace("→  ", "→ ")

    if multi and len(events) == 1 and events[0][1] == 1:
        events[0][1] = multi

    ty = "→".join(w if c == 1 else f"{w}×{c}" for w, c in events)
    if wipe:
        ty = f"{ty}+灭队" if ty else "灭队"

    if dist is not None:
        text = f"{text}（{dist} 米）" if text else f"{dist} 米"
    if not ty:
        ty, text = note, note
    return ty, text


def source_label(src):
    """从录播文件名推 来源：2026-12-08-20-12-16.mp4 -> 12-08；同日多文件再加 HH:MM。"""
    base = os.path.splitext(os.path.basename(src))[0]
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})[-_](\d{2})[-_](\d{2})", base)
    if m:
        return f"{m.group(2)}-{m.group(3)}", f"{m.group(2)}-{m.group(3)} {m.group(4)}:{m.group(5)}"
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", base)
    if m:
        return f"{m.group(2)}-{m.group(3)}", f"{m.group(2)}-{m.group(3)}"
    return base, base


def tc(sec):
    """秒 -> H:MM:SS.s（源文件时间码）。"""
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec - h * 3600 - m * 60
    return f"{h}:{m:02d}:{s:04.1f}"


def probe(path):
    """成片时长（秒）。优先 imageio-ffmpeg，失败返回 0。"""
    try:
        sys.path.insert(0, os.path.join(WS, "bin", "py"))
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = "ffmpeg"
    try:
        p = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, timeout=600)
        for line in p.stderr.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if line.startswith("Duration:"):
                t = line.split("Duration:")[1].split(",")[0].strip()
                h, mi, se = t.split(":")
                return int(h) * 3600 + int(mi) * 60 + float(se)
    except Exception:
        pass
    return 0.0


def load_plan(path):
    data = json.load(open(path, encoding="utf-8"))
    shots = []
    for i, sh in enumerate(data, start=1):
        src = sh.get("src") or sh.get("source") or ""
        a = float(sh.get("in", 0))
        b = float(sh.get("out", 0))
        note = sh.get("note", "")
        ty = sh.get("type") or ""
        text = sh.get("text") or ""
        if not ty:
            ty, auto = parse_note(note)
            if not text:
                text = auto
        if not text:
            text = norm(note)
        shots.append({"i": i, "src": src, "in": a, "out": b,
                      "type": ty, "text": text, "label": sh.get("label", "")})
    return shots


def build(plan_path, video=None, speed=SPEED_DEFAULT):
    shots = load_plan(plan_path)
    labels = {}
    for sh in shots:
        short, full = source_label(sh["src"])
        labels.setdefault(short, set()).add(full)
    for sh in shots:
        short, full = source_label(sh["src"])
        if sh["label"]:
            sh["label"] = sh["label"]
        else:
            sh["label"] = full if len(labels.get(short, ())) > 1 else short

    total_src = sum(sh["out"] - sh["in"] for sh in shots)
    lines = ["| # | 来源 | 类型 | 内容 | 入点 | 出点 | 时长 |",
             "|---|---|---|---|---|---|---|"]
    for sh in shots:
        dur = sh["out"] - sh["in"]
        lines.append("| {} | {} | {} | {} | {} | {} | {:.1f}s |".format(
            sh["i"], sh["label"], sh["type"], sh["text"],
            tc(sh["in"]), tc(sh["out"]), dur))
    lines.append("| — | 合计 {} 段 | | | | | {:.1f}s（源）/ {:.1f}s（1.1x） |".format(
        len(shots), total_src, total_src / speed))

    rows = [["#", "来源", "类型", "内容", "入点", "出点", "时长(秒)", "成片时长(秒)"]]
    for sh in shots:
        dur = sh["out"] - sh["in"]
        rows.append([sh["i"], sh["label"], sh["type"], sh["text"],
                     tc(sh["in"]), tc(sh["out"]), f"{dur:.1f}", f"{dur / speed:.1f}"])

    head = [f"清单：{os.path.basename(plan_path)} · {len(shots)} 段 · "
            f"源素材 {total_src:.1f}s · 1.1x 后 {total_src / speed:.1f}s"]
    if video:
        d = probe(video)
        if d:
            head.append(f"成片：{os.path.basename(video)} · {d:.2f}s · "
                        f"平均每段 {d / len(shots):.2f}s")
        else:
            head.append(f"成片：{os.path.basename(video)}（时长没读到）")
    out = "\n".join(head) + "\n\n" + "\n".join(lines)
    return out, rows, head[0]


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    plan_path = args[0]
    video = md_out = csv_out = None
    speed = SPEED_DEFAULT
    i = 1
    while i < len(args):
        a = args[i]
        if a == "--video":
            video = args[i + 1]; i += 2
        elif a == "--md":
            md_out = args[i + 1]; i += 2
        elif a == "--csv":
            csv_out = args[i + 1]; i += 2
        elif a == "--speed":
            speed = float(args[i + 1]); i += 2
        else:
            print(f"未知参数 {a}")
            return 2
    md, rows, _ = build(plan_path, video, speed)
    print(md)
    if not md_out and video:
        md_out = os.path.splitext(video)[0] + "_清单.md"
    if not csv_out and video:
        csv_out = os.path.splitext(video)[0] + "_清单.csv"
    if md_out:
        os.makedirs(os.path.dirname(os.path.abspath(md_out)), exist_ok=True)
        open(md_out, "w", encoding="utf-8").write(md + "\n")
        print(f"\n已写 {md_out}")
    if csv_out:
        with open(csv_out, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows(rows)
        print(f"已写 {csv_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
