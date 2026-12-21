# 美区 TikTok 影视选片 · Film Scout

为选片人员与剪辑组筛选影片、比较解说／切片／混剪方案，复盘单条作品首日表现。首测标准为发布后 24 小时内播放量达到 100,000。编辑评分用于排列试剪顺序，不能作为爆款概率。

## 在团队中使用

工作区管理员可在 [ChatGPT 插件](https://chatgpt.com/plugins) 的管理入口选择“添加 → 导入插件市场”。来源填 `https://github.com/Azeng947/film-scout`，路径留空，分支选 `main`。使用有仓库读取权限的 GitHub 账号授权，按需配置工作区的成员范围。导入完成后检查状态，成员可搜索“美区 TikTok 影视选片”并安装。

Codex CLI 用户可直接添加这个公开插件市场。

```sh
codex plugin marketplace add Azeng947/film-scout --ref main
codex plugin add film-scout@film-scout-team
```

安装后在新对话中选择“美区 TikTok 影视选片”并提出需求。

> 从这批片里挑 5 部适合美国 TikTok 的影片。给每部片最强场景、剪法、同类首日证据和反例，分清可派与待验证。

[技能说明](skills/film-scout/SKILL.md) · [派片模板](skills/film-scout/assets/picks.csv) · [结果模板](skills/film-scout/assets/results.csv) · [复盘规则](skills/film-scout/references/feedback.md) · [代码来源与许可](skills/film-scout/references/integrations.md)

脚本使用 Python 3.10 及以上版本。扫描原片时另需 FFmpeg。使用有权限的片源与账号数据，个人记录和真实业务表请保存到各自的工作区，避免提交到插件仓库。

## 维护

本仓库的 [市场清单](../../.agents/plugins/marketplace.json) 只列出本插件。版本在 [插件清单](.codex-plugin/plugin.json) 中维护。更新时先在本地测试，提升插件版本后提交到 `main`。工作区首次导入完成后，可查看[官方同步说明](https://learn.chatgpt.com/docs/enterprise/plugin-management)检查后续同步。
