# 五个项目如何整合

本技能把片源、受众、剪法和发布后的结果放进同一套选片决策。基础流程由 Codex 做研究和判断，随包脚本负责字幕定位、镜头取样、分数复算和账号对照。无需一次安装五套软件。

| 上游 | 在本技能中的作用 | 实际集成范围 |
|---|---|---|
| [Marvae / douban-cli](https://github.com/Marvae/douban-cli/tree/main/skills/douban-cli) | 补充中文片名、相似影片与口碑 | 可选本机命令行。已安装时可用 `douban movie "片名"`、`douban rank 悬疑`，先看当前版本帮助。未安装时查公开发行页即可。 |
| [影视解读赛道定位](https://github.com/old0322/film-interpretation-methodology-course/tree/main/position-film-interpretation-niche) | 从观众处境找合适影片 | 将长期选题问题改写成“第一次刷到也能看懂的矛盾”，独立编写操作规则。 |
| [KV 电影化叙事](https://github.com/Kvxw1105/kv-skills/tree/main/skills/kv-cinematic-intelligence-narrative) | 参考分项判断、反转与兑现 | 为三种剪法独立实现 `rank.py` 与 `opportunities.py`，2.0 结合供需、评论、场景和时机排序。 |
| [Zenstory / video-recap-skills](https://github.com/zenstory-ai/video-recap-skills) | 从原片定位场景，按成片形式选镜头 | `cues.py` 改编了上游字幕解析和镜头分段代码。另写了 FFmpeg 画面变化扫描、关键词检索和窗口抽帧。 |
| [影视解说热度研究](https://github.com/NJUROBBIE/film-commentary-lab) | 对照选题判断和历史表现 | 采用“先筛选、再回看”的思路，独立实现 `review.py`。原项目基于抖音，仓库未提供训练权重，这里没有移植预测模型。 |

## 代码出处与可选交接

改编部分来自 PiteChen 的 [_subtitles.py](https://github.com/zenstory-ai/video-recap-skills/blob/main/skills/video-recap/scripts/_subtitles.py) 和 [frames.py](https://github.com/zenstory-ai/video-recap-skills/blob/main/skills/video-recap/scripts/frames.py)，保留 [MIT 许可及版权声明](video-recap-LICENSE.txt)。对短镜头、取样上限、窗口边界和字幕数字行进行了调整。其余项目未将源码或整套提示词复制进本包。

若用户需要后续成片且已有 `video-recap`，可以把核实过的片源路径、时间轴、首帧构想、原声要求和目标画幅交给该工具，再按其自身规范建工程。当前技能交付选片判断、试剪方案和复盘，不自带配音模型、渲染器、TikTok 私有后台或发布功能。市场研究需要可访问的实时来源或用户数据。
