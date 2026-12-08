# -*- coding: utf-8 -*-
"""三角洲 AI 单位名单（判定横幅里那个名字是不是 AI，不是玩家）。

用法：
    from ai_names import is_ai_name
    is_ai_name("哈夫克盾兵")   -> True
    is_ai_name("巨噬鲨")       -> True
    is_ai_name("白给小阳阳")   -> False

规则（2026-12-09 用户定）：
  * 哈夫克前缀的普通士兵 / 盾兵 / 机枪兵 / 喷火兵 / 狙击兵 / 火箭兵 / 重装净化者 = AI
  * 阿萨拉卫队系（阿萨拉盾兵 / 阿萨拉卫士）= AI
  * 精英/首领单位：阿隆索·哈德森、毁灭者 H100、阿娜伊斯·德穆兰、巨噬鲨 = AI
  * OCR 会把「哈夫克」认成 关克 / 夫克 / 哈克 / 呤克 / 唏床 / 眙关克 …，所以按「特征字 + 兵种后缀」双条件判
"""

# 前缀/家族特征（OCR 变体尽量收全）
AI_FAMILY = (
    "哈夫克", "哈克", "夫克", "关克", "呤克", "唏床", "哈贡", "夫霓", "末京",
    "阿萨拉", "哈德森", "阿隆索", "阿娜伊斯", "德穆兰",
)

# 兵种后缀（玩家昵称极少以这些结尾，命中即 AI）
AI_UNIT = (
    "士兵", "盾兵", "机枪兵", "喷火兵", "狙击兵", "火箭兵", "净化者", "重装净化",
    "毁灭者", "H100",
    # OCR 常见残字（「士兵」被认成 士0 / 士只 / 士乒 / 克士 …）
    "克士", "克乒", "克兵", "士0", "士只", "士乒", "盾只", "枪兵",
)

# 精英单位（整名匹配即可，也很少被玩家取）
AI_ELITE = ("巨噬鲨", "巨噬")


def is_ai_name(name: str) -> bool:
    """判断横幅里「击败/击倒」后面那个名字是不是 AI 单位。"""
    if not name:
        return False
    n = name.strip()
    if any(k in n for k in AI_ELITE):
        return True
    if any(k in n for k in AI_FAMILY):
        return True
    return any(k in n for k in AI_UNIT)


if __name__ == "__main__":
    tests = ["哈夫克盾兵", "哈夫克狙击兵", "重装净化者", "阿萨拉卫队", "阿隆索·哈德森",
             "毁灭者H100", "阿娜伊斯·德穆兰", "巨噬鲨", "巨噬鲨影", "白给小阳阳",
             "下士陈小刀", "单野爱富婆", "Slaughter77", "今风叙"]
    for t in tests:
        print(("AI  " if is_ai_name(t) else "人  ") + t)
