# 本地拉片

在技能目录运行，文件参数使用绝对路径，抽帧放到本次工作区的新子目录。Python 3.10+，字幕与评分仅需标准库，视频扫描还要 FFmpeg。找不到命令时可用 `--ffmpeg` 传实际可执行文件路径。脚本只读输入，不上传素材。

## 有 SRT 或 WebVTT

```bash
python scripts/cues.py --subs "movie.srt"
python scripts/cues.py --subs "movie.vtt" --keyword "future" --keyword "minutes"
python scripts/cues.py --subs "movie.srt" --start 90 --end 135
```

字幕需为 UTF-8。输出原始时间轴的秒数。多个词取任一命中，命中后扩大窗口读前后文。先核对版本与音画偏移。字幕空白处可能正是动作高潮，不能只靠检索对白。仅有字幕时标“字幕候选”，不确认表情或剪点。

## 有本地视频

```bash
python scripts/cues.py --video "movie.mp4" --start 90 --end 135 --threshold 0.3 --step 2 --frames "review-01" --limit 16
```

- 先确认片长再设窗口。`--video` 可与 `--subs` 同用。未给 `--frames` 时只返回疑似切点与取样建议。`--step` 是长镜头分段取样的最大步长。`--threshold` 是画面变化阈值，调低会多报。`--limit` 仅限制从头开始实际抽出的图片数。后半段没覆盖时另取窗口。
- 输出 `cuts` 为检测到的明显画面变化，`windows` 为便于看图的分段，`sample` 为对应源秒数。长镜头取样分界不等于真实切点。闪光、字幕和快速运镜也可能触发检测。确认候选后回看连续片段、原声和衔接，核实第一帧静音可读、动作没被裁切，并记录来源版本。
- 混剪按片源分别跑，写出“片源 / 起止时间 / 动作方向 / 视线 / 情绪 / 接到哪一镜 / 原声 / 待核风险”。切片要标出独立可懂的最早入点和完整反应后的最晚出点。解说要标出哪些画面能证明旁白。

输出时把已核时间码、字幕候选和概念镜头分开。只有静态图不能说听过台词，没有音乐就不标具体鼓点。后续确需生成剪辑工程时，参考[可选工具](integrations.md)。
