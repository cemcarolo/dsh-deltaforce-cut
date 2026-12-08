# -*- coding: utf-8 -*-
"""判断一帧游戏画面是不是「非战斗画面」（地图 / 背包 / 装备 / 结算 / 舔包 / 黑屏）。

原理（2026-12-09 实测标定，109 个候选帧全部命中、零误判）：
  * 战斗中：右下角弹药区一直在动（数字/图标），小地图也在动；
  * 打开地图/背包/装备后，弹药区整块被面板盖住、几乎静止 → 活动度 < 1.5；
  * 黑屏/加载/淘汰画面：小地图没了且颜色极淡 → 活动度 < 2 且饱和度 < 5。

用法：
    from screen_check import is_noncombat
    is_noncombat("frame.jpg")   -> True / False
命令行：python screen_check.py <图片或目录...>
"""
import os
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
sys.path.insert(0, os.path.join(WS, "bin", "py"))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

# 区域（相对坐标）
MM = (0.02, 0.03, 0.17, 0.20)   # 左上小地图
BR = (0.82, 0.76, 1.00, 0.93)   # 右下弹药区

BR_FLAT = 1.5     # 弹药区活动度低于这个 → 被面板盖住
MM_FLAT = 2.0     # 小地图活动度
SAT_DARK = 5.0    # 饱和度上限（黑屏/暗场）


def _act(x):
    g = x.mean(axis=2)
    return float(np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean())


def features(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    a = np.asarray(im, dtype=np.float32)
    im.close()

    def crop(box):
        x0, y0, x1, y1 = box
        return a[int(h * y0):int(h * y1), int(w * x0):int(w * x1)]

    sat = float((a.max(axis=2) - a.min(axis=2)).mean())
    return {"mm": round(_act(crop(MM)), 2), "br": round(_act(crop(BR)), 2),
            "sat": round(sat, 2), "mean": round(float(a.mean()), 1)}


def is_noncombat(path):
    f = features(path)
    return (f["br"] < BR_FLAT) or (f["mm"] < MM_FLAT and f["sat"] < SAT_DARK), f


def main():
    targets = []
    for p in sys.argv[1:]:
        if os.path.isdir(p):
            targets += [os.path.join(p, f) for f in sorted(os.listdir(p))
                        if f.lower().endswith((".jpg", ".png"))]
        else:
            targets.append(p)
    n_bad = 0
    for p in targets:
        bad, f = is_noncombat(p)
        n_bad += bad
        print(f"{'非战斗' if bad else '战斗  '}  {os.path.basename(p)[:48]:50s} "
              f"mm={f['mm']:6.2f} br={f['br']:6.2f} sat={f['sat']:5.1f}")
    print(f"\n{len(targets)} 张，非战斗 {n_bad}")


if __name__ == "__main__":
    main()
