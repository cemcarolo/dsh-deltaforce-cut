"""判定每个命中帧是不是「观战/倒地」状态：底栏那条绿色横条是观战标志。

看证据图（上=横幅、下=底栏）最后 12% 高度的颜色：
绿通道明显高于红/蓝 → 处于等待救援/观战，画面里的击杀不是本人打的。

用法：python tag_spectate.py <tag...>
产物：<tag>/hits_tagged.txt（时间 \t 观战? \t 文本）
"""
import glob
import os
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
RT = os.path.join(WS, "proj", "render_tmp")
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402


def spectate_score(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    strip = im.crop((0, int(h * 0.88), w, h)).resize((80, 8))
    a = np.asarray(strip, dtype=np.float32)
    im.close()
    r, g, b = a[..., 0].mean(), a[..., 1].mean(), a[..., 2].mean()
    # 绿色横条：G 显著高于 R/B，且不是黑
    return float(g - (r + b) / 2), (r, g, b)


def main():
    tags = sys.argv[1:] or [os.path.basename(p) for p in glob.glob(os.path.join(RT, "s12*"))]
    for tag in labels(tags):
        d = os.path.join(RT, tag)
        bf = os.path.join(d, "banner.txt")
        if not os.path.exists(bf):
            continue
        rows = []
        n_spec = 0
        for line in open(bf, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line.strip():
                continue
            t, txt = line.split("\t", 1)
            jp = os.path.join(d, "hits", f"hit_{float(t):08.2f}.jpg")
            score, rgb = (0.0, (0, 0, 0))
            if os.path.exists(jp):
                score, rgb = spectate_score(jp)
            spec = score > 25
            n_spec += spec
            rows.append((float(t), spec, txt, round(score, 1)))
        with open(os.path.join(d, "hits_tagged.txt"), "w", encoding="utf-8") as f:
            for t, spec, txt, sc in rows:
                f.write(f"{t:9.2f}\t{'SPEC' if spec else 'POV '}\t{sc:6.1f}\t{txt[:80]}\n")
        print(f"{tag}: {len(rows)} 条，观战 {n_spec}，疑似本人 {len(rows)-n_spec}")


def labels(tags):
    return tags


if __name__ == "__main__":
    main()
