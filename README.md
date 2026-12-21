# Film Scout · 美区 TikTok 影视选片

为影视团队挑选电影、剧集和短剧，比较解说、切片、混剪三种做法。根据原片场景、美国受众需求和同题样本决定优先试剪哪一部。

**首日判断标准**为单条作品发布后 24 小时内达到 100,000 次播放。每部片预先指定一条首测，单独统计全部成片的达标率。缺少原片或平台证据时会标注待验证。选片分数用于比较方案，无法保证实际播放量。

## 2.0 选片规则

- 从榜单变化、影星新闻、高分冷门片和美国档期找候选，再核查同行表现、评论问题、相似影片和历史片段。
- 区分同片、同幕、同切法与已回答的版本。短版多但完整解答少时，结合具体追问判断是否优先尝试一分钟以上的版本。
- 记录五种决策并按主路径复盘。美国院线与流媒体分开登记，选题时检查未来两周。提供[模拟输入与评分口径](plugins/film-scout/skills/film-scout/references/scoring.md)，旧输入兼容历史回放。
- 研究和核实由技能与当前可用工具完成。脚本按输入复算，没有连接任何人的 TikTok 账号。对缺证据的方案保留待查项。

## 安装到 Codex

在支持插件的 Codex CLI 中运行以下命令。

```sh
codex plugin marketplace add Azeng947/film-scout --ref main
codex plugin add film-scout@film-scout-team
```

新开对话后选择「美区 TikTok 影视选片」，也可以直接提及 `$film-scout`。

> $film-scout 从我的片库筛出 5 部适合美区 TikTok 的影片，给出优先场景、推荐形式、撞题风险和首日证据。

团队管理员可以按[官方 GitHub 导入说明](https://learn.chatgpt.com/docs/enterprise/plugin-management)，使用仓库地址 `https://github.com/Azeng947/film-scout`，路径留空，分支选择 `main`。GitHub 公开分发与 OpenAI 公共插件目录上架相互独立。

## 文件与使用

- [完整技能说明](plugins/film-scout/skills/film-scout/SKILL.md) · [评分规则](plugins/film-scout/skills/film-scout/references/scoring.md) · [验收与复盘](plugins/film-scout/skills/film-scout/references/feedback.md)
- [派片表](plugins/film-scout/skills/film-scout/assets/picks.csv) · [结果表](plugins/film-scout/skills/film-scout/assets/results.csv) · [案例](plugins/film-scout/skills/film-scout/references/example.md)
- [插件与工作区配置](plugins/film-scout/README.md) · [市场清单](.agents/plugins/marketplace.json) · [上游来源与许可](plugins/film-scout/skills/film-scout/references/integrations.md)

工具脚本使用 Python 3.10 或更高版本，视频画面扫描另需 FFmpeg。请把真实账号数据、历史表和影视素材留在自己的工作区，不要提交到公开仓库。
