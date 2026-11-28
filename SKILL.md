---
name: dsh-deltaforce-cut
description: Use when cutting 《三角洲行动》 Delta Force gameplay recordings into kill highlights (「剪出击杀操作」), or when scanning DVR clips for kills/灭队, judging which banner text is a real kill versus an assist or an AI soldier, rendering a preview MP4, or generating a JianyingPro (剪映) draft from timecodes. Carries this machine's paths, the user's editing taste, the scan/render/draft scripts, and the accumulated pitfalls.
---

# 三角洲击杀高光剪辑

把游戏录像剪成击杀集锦，并落成剪映草稿。**先读本文的固定事实和口味，再动手，别重新摸索。**

## 1. 固定事实（这台机器）

| 项 | 值 |
|---|---|
| 素材来源 | `E:\nvidia缓存视频\即时回放\Delta Force\*.DVR.mp4`（NVIDIA 即时回放，通常每段 **5:00、2560×1440@120fps、含音轨**） |
| 工作区 | `C:\Users\Administrator\Documents\deepseek-harness\default-workspace` |
| 素材库 | `E:\deepseek的专属文件夹`：`03_成品` 出片、`04_配方库`、`05_分析`、`06_脚本`、`索引.jsonl` |
| 剪映 | 程序 `E:\剪映\JianyingPro\11.8.3.14813`，草稿 `E:\剪映\JianyingPro Drafts`，`JY_INSTALL_DIR` 已指向该版本 |
| Python | `C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`；第三方库在 `bin\py`（numpy/Pillow/imageio-ffmpeg/winsdk） |
| ffmpeg | `bin\py\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe`（脚本里用 `imageio_ffmpeg.get_ffmpeg_exe()` 取） |

**别用 PowerShell 内联 `python -c` 传中文**，会乱码；脚本写成 `.py` 文件再跑。

## 2. 用户口味（硬规则，违反必返工）

- **1.1 倍速**是全片基调。**不要擅自加变速点**——0.5x 慢动作和模糊都被明确否过，除非他这次点名要。
- **用原素材分辨率，不留白边**（源 2560×1440 就出 2560×1440，不做 1080p 信箱）。
- **每段素材是一整条连续区间**，不许中间切开重拼（"不要分割原素材"）。
- **高光 = 击杀 + 技能操作**。跑图、捡东西、看地图、开箱子不要。
- **击杀播报比画面晚 1–3 秒**：入点要卡在**开枪/击杀动作**，不是横幅出现时。
- **助和不收、小兵不收**（判读见 §3）。
- 连杀/灭队整段保留，不为了节奏切碎。
- **不要 BGM、字幕、贴纸、转场**，他不说要就不加。转场还会导致草稿片段重叠报错。
- 他按**编号**纠正（"第3段往前从4分45秒开始"）——只改那一段，别顺手动别的。
- 素材不够就出短的，**不硬凑**。

## 3. 判读横幅（最容易错的一步）

必须把横幅区域裁出来**肉眼看原文**，不能只信 OCR 关键词命中：

| 横幅原文 | 判定 |
|---|---|
| `击败 <玩家名>` | ✅ 真击杀（最有价值） |
| `击败 <玩家名>` + `灭队！` | ✅✅ 优先，通常做压轴 |
| `协助击败 <玩家名>`（握手图标） | ❌ 助攻，剔除 |
| `击中头部 击倒 <玩家名>` | ⚠️ 击倒；同段后面常有 `击败`，合并成一段用 |
| `远距离 <XX>米` + 无名字/小红人图标 | ❌ 小兵或杂鱼 |
| 结算界面里的"击败干员"、`战损比`/`撤离率` | ❌ OCR 误报（那是上一局结算，不是击杀） |
| 装备栏、地图、背包界面 | ❌ 剔除 |

**判读实例（校准用）**：`击败 还要离别`（21:52，AWM 两枪）真击杀；`协助击败 小瞒a` 剔除；`击败 感敏怪66` + `灭队！` 真击杀；`协助击败 人生如若初见y` + `远距离 49米` 剔除；`击败 月明松雪` + `灭队！`（46米）真击杀。

## 4. 标准流程

1. **探测**：`ffmpeg -i <文件>` 看时长/分辨率/fps。
2. **扫描**：`python proj\scan_new.py <tag> <文件1> [文件2...]`
   → 产出 `proj\render_tmp\<tag>\report.txt`：OCR 横幅事件（6fps，底部中区裁切）+ 音频高能段（0.5s 窗口 RMS）。
   - 音频高能段只是**交叉验证**：有枪声没横幅 = 可能漏，要复查；有横幅没枪声 = 可能是结算界面。
3. **判读**：按 §3 分类，把有疑问的时间点在横幅区裁图确认。
4. **定位动作时刻**：`python proj\transients_new.py "标签|<路径>|<起>|<止>"`
   → 10ms 精度找枪声瞬态。入点 = 最大瞬态前 1–2 秒。
5. **出分镜表**：`# / 来源 / 入点–出点 / 时长 / 内容`，编号给他确认。
6. **渲染预览** → 抽帧自检横幅在画面里 → 交付。
7. 确认后**落剪映草稿**。

## 5. 渲染（ffmpeg）

模板：`proj\cut_1127.py`（改 `SRC` / `SHOTS` / `OUT_NAME` 即可）。

关键参数（已验证）：

```
-vf "setpts=PTS/1.1,fps=60,scale=2560:1440,setsar=1"
-af "atempo=1.1,aresample=48000"
-pix_fmt yuv420p -r 60 -crf 20 -preset veryfast
```

- 逐段渲染到 `proj\render_tmp\<tag>\sNN.mp4`，用 `concat -c copy` 拼接，再统一加 0.45s 结尾淡出（`fade` / `afade`）+ `highpass=f=90,afftdn=nf=-25`。
- **不要 pad**，不要模糊。
- 输出到 `03_成品\三角洲_击杀剪辑_<YYYYMMDD>_v<N>.mp4`，同时写 `_plan.json`。

## 6. 剪映草稿

模板：`proj\build_draft_1126.py`。

1. **先启动剪映**（`Start-Process JianyingPro.exe`，等主窗口标题变「剪映专业版」）——加密依赖它的 `videoeditor.dll`。
2. `W,H = 2560,1440`、`FPS=60`、每段 `speed=1.1`。
3. 段间 `cursor += out_dur + 0.002` 防 `SegmentOverlap`。
4. 保存后手动改写 `draft_content.json`（补 `canvas_config`）和 `draft_meta_info.json`：**先读后写**，不要先 `open(path,'wb')` 再读。
5. 封面用成片真实帧：`ffmpeg -ss <秒> -i <成片> -frames:v 1 -vf scale=480:270 draft_cover.jpg`。
6. **验证别看解密**（见 §7），看剪映首页是否列出该草稿 + 显示时长是否等于预期。

## 7. 踩过的坑

| 症状 | 解法 |
|---|---|
| `decrypt failed: ok_flag=True, output_len=0` | **本机解密恒失败**，连已验证能打开的旧草稿也失败（做过对照实验）。别用它验证草稿 |
| `encrypt failed: output_len=0` | 剪映没运行；或自己的 bug：先截断文件再读 |
| `SegmentOverlap` | 段间留 ≥2ms；转场会延长片段导致重叠 |
| `DraftCryptoProcessError: videoeditor.dll not found` | 剪映自动升级换了目录，改 `JY_INSTALL_DIR` |
| 蒙版渲染全黑 | 该 fork 写的蒙版在 11.8 不可用，改用缩放/白底近似 |
| `超出素材时长` | 出点 clamp 到 `duration - 0.05` |
| OCR 命中一堆"击败"但没有击杀 | 多半扫到结算界面/UI 文字，必须看画面 |
| 找剪映窗口 | 用进程名 `JianyingPro`；主窗口标题是「剪映专业版」 |

## 8. 辅助脚本（都在 `proj\`）

| 脚本 | 用途 |
|---|---|
| `scan_new.py` | OCR 横幅 + 音频高能段，一次跑完 |
| `transients_new.py` | 指定窗口找枪声瞬态（10ms） |
| `cut_1127.py` / `cut_1126_v3.py` | 渲染成片模板 |
| `build_draft_1126.py` | 生成剪映草稿模板 |
| `sheet.py` | 从成片抽帧拼图自检 |
| `hud_strip.py` | 从源片裁横幅/HUD 区域拼图（看 kill feed 原文） |
| `capture_window.py` | PrintWindow 抓剪映窗口（标题传「剪映专业版」） |
| `list_windows.py` | 列剪映所有窗口 hwnd/标题/矩形 |

## 9. 交付节奏

1. 先给**分镜表**（带编号和时间码）——他可以只回"第3段往前从4分45秒开始"。
2. 渲染预览 mp4，交付时说明**排除了哪些**（助和/小兵/结算界面），并给出抽帧证据。
3. 他确认后才落草稿。
4. 新版本 `v2`、`v3`…；他确认后**主动问是否删旧版**，别让 `03_成品` 堆版本。
5. 语气：先结论，再细节；错了直说，别绕。
