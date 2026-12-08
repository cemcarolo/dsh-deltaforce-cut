"""扫描结果汇总：剔观战帧、剔 AI/面板噪声，6 秒内的横幅并成一段，列出候选。

用法：python summarize_hits.py [tag...]
"""
import glob
import os
import re
import sys

WS = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace"
RT = os.path.join(WS, "proj", "render_tmp")
sys.path.insert(0, os.path.join(WS, "proj", "pkg", "dsh-deltaforce-cut", "scripts"))
from ai_names import is_ai_name  # noqa: E402
MENU = ("战损比", "撤离率", "击败干员", "对局", "时长", "总伤害", "伤害总数", "命中率",
        "个人信息", "赛季", "战绩", "安全箱", "撤离成功", "撤离失败", "仓库")
GAP = 6.0


def classify(txt):
    m = re.search(r"(协助)?(击败|击倒)(.*)", txt)
    if not m:
        return ("other", txt)
    assist, verb, rest = bool(m.group(1)), m.group(2), m.group(3)
    if is_ai_name(rest):
        return ("ai", rest)
    if len(rest.strip()) < 2:
        return ("other", rest)
    if assist:
        return ("assist", rest)
    return (verb, rest)


def read_tags(tag):
    """返回 {t: (is_spectate, is_noncombat)}"""
    f = os.path.join(RT, tag, "hits_tagged.txt")
    d = {}
    if os.path.exists(f):
        for line in open(f, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2:
                spec = p[1].strip() == "SPEC"
                bad = len(p) >= 4 and p[3].strip() == "NONCOMBAT"
                d[float(p[0])] = (spec, bad)
    return d


def main():
    tags = sys.argv[1:] or sorted(os.path.basename(p) for p in glob.glob(os.path.join(RT, "s12*")))
    total = []
    for tag in tags:
        bf = os.path.join(RT, tag, "banner.txt")
        if not os.path.exists(bf):
            continue
        tags = read_tags(tag)
        rows = []
        for line in open(bf, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line.strip():
                continue
            t, txt = line.split("\t", 1)
            t = float(t)
            if any(m in txt for m in MENU):
                continue
            spec, bad = tags.get(t, (False, False))
            if spec:
                continue
            kind, rest = classify(txt)
            rows.append((t, kind, rest, txt, bad))
        combos, cur = [], None
        for r in rows:
            r = r[:4] + r[4:5]
            if cur and r[0] - cur["end"] <= GAP:
                cur["items"].append(r)
                cur["end"] = r[0]
            else:
                if cur:
                    combos.append(cur)
                cur = {"start": r[0], "end": r[0], "items": [r]}
        if cur:
            combos.append(cur)
        for c in combos:
            if c["items"][0][4] or c["items"][-1][4]:
                continue  # 首/尾一帧是非战斗画面 → 整段剔（用户 2026-12-09 定）
            kinds = [x[1] for x in c["items"]]
            if all(k in ("ai", "other") for k in kinds):
                continue
            wipe = any("灭队" in x[3] for x in c["items"])
            real = [x for x in c["items"] if x[1] in ("击败", "击倒")]
            kills = [x for x in c["items"] if x[1] == "击败"]
            assists = [x for x in c["items"] if x[1] == "assist"]
            knocks = len(real) - len(kills)
            score = len(kills) * 3 + (3 if wipe else 0) + knocks * 2 + len(assists)
            total.append({"tag": tag, "t0": round(c["start"], 2), "t1": round(c["end"], 2),
                          "wipe": wipe, "kills": len(kills), "real": len(real),
                          "assist": len(assists), "score": score,
                          "items": [(x[0], x[1], x[2][:26]) for x in c["items"]]})
    total.sort(key=lambda x: (-x["score"], x["t0"]))
    print(f"共 {len(total)} 段\n")
    for i, x in enumerate(total, 1):
        print(f"#{i:<3} [{x['tag']}] {x['t0']:8.2f}-{x['t1']:8.2f} 击败{x['kills']} 击倒{x['real']-x['kills']}"
              f" 助攻{x['assist']}{' 灭队' if x['wipe'] else ''}  score={x['score']}")
        for t, k, rest in x["items"]:
            print(f"        {t:9.2f} {k:5} {rest}")


if __name__ == "__main__":
    main()
