# -*- coding: utf-8 -*-
"""给每条横幅命中打两个标签：观战（SPEC）与非战斗画面（NONCOMBAT）。

* SPEC：底栏那条绿色救援条（等待救援 / 退出观战）→ 画面里的击杀不是本人打的
* NONCOMBAT：整帧缩略图判定为 地图 / 背包 / 装备 / 结算 / 黑屏 → 横幅是"挂在非战斗界面上"的，
  这种段一律不收（用户 2026-12-09 定）

用法：python tag_spectate.py <tag...>
产物：<tag>/hits_tagged.txt （时间 \t POV|SPEC \t 分数 \t NONCOMBAT? \t 文本）
"""
import glob
import os
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
RT = os.path.join(WS, "proj", "render_tmp")
sys.path.insert(0, os.path.join(WS, "bin", "py"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from screen_check import is_noncombat  # noqa: E402


def spectate_score(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    strip = im.crop((0, int(h * 0.88), w, h)).resize((80, 8))
    a = np.asarray(strip, dtype=np.float32)
    im.close()
    r, g, b = a[..., 0].mean(), a[..., 1].mean(), a[..., 2].mean()
    return float(g - (r + b) / 2)


def main():
    tags = sys.argv[1:] or [os.path.basename(p) for p in glob.glob(os.path.join(RT, "s12*"))]
    for tag in tags:
        d = os.path.join(RT, tag)
        bf = os.path.join(d, "banner.txt")
        if not os.path.exists(bf):
            continue
        rows, n_spec, n_bad = [], 0, 0
        for line in open(bf, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line.strip():
                continue
            t, txt = line.split("\t", 1)
            ts = float(t)
            ev = os.path.join(d, "hits", f"hit_{ts:08.2f}.jpg")
            th = os.path.join(d, "hits", f"thumb_{ts:08.2f}.jpg")
            sc = spectate_score(ev) if os.path.exists(ev) else 0.0
            spec = sc > 25
            bad = is_noncombat(th)[0] if os.path.exists(th) else False
            n_spec += spec
            n_bad += bad
            rows.append((ts, spec, sc, bad, txt))
        with open(os.path.join(d, "hits_tagged.txt"), "w", encoding="utf-8") as f:
            for ts, spec, sc, bad, txt in rows:
                f.write(f"{ts:9.2f}\t{'SPEC' if spec else 'POV '}\t{sc:6.1f}\t"
                        f"{'NONCOMBAT' if bad else '-'}\t{txt[:80]}\n")
        print(f"{tag}: {len(rows)} 条，观战 {n_spec}，非战斗 {n_bad}")


if __name__ == "__main__":
    main()
