"""从 banner.txt 里挑出「值得人眼复核」的候选：剔 AI 小兵、剔结算/面板噪声。

用法：python filter_hits.py <tag...>
"""
import os
import re
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
RT = os.path.join(WS, "proj", "render_tmp")
AI = ("哈夫克", "夫克", "关克", "克士兵", "盾兵", "机枪", "狙击", "士兵", "哈关", "怡美克", "唏床")
# 名字里出现这些字，基本就是哈夫克系 AI（OCR 各种错写都逃不掉）
AI_CH = ("哈", "夫", "克", "呤", "唏", "床", "盾", "狙", "枪", "兵")
MENU = ("战损比", "撤离率", "击败干员", "对局", "时长", "总伤害", "伤害总数", "命中率",
        "个人信息", "赛季", "战绩", "安全箱", "撤离成功", "撤离失败", "装备", "仓库")


def main():
    for tag in sys.argv[1:]:
        p = os.path.join(RT, tag, "banner.txt")
        if not os.path.exists(p):
            print(f"=== {tag}: 无 banner.txt")
            continue
        keep = []
        for line in open(p, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line.strip():
                continue
            t, txt = line.split("\t", 1)
            if any(a in txt for a in AI):
                continue
            # 只取「击败/击倒」后面的名字，名字里带 AI 特征字就丢掉
            m = re.search(r"(?:协助)?(?:击败|击倒)(.*)", txt)
            name = m.group(1) if m else txt
            if any(c in name for c in AI_CH):
                continue
            if any(m in txt for m in MENU):
                continue
            keep.append((float(t), txt))
        print(f"\n=== {tag}: 候选 {len(keep)}")
        for t, txt in keep:
            print(f"  {t:9.2f}  {txt[:70]}")


if __name__ == "__main__":
    main()
