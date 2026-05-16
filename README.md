# Dashen + dbskill Bridge System MVP

这是一个本地 Python 版桥接系统 MVP：

```text
passport.txt + X 数据 CSV
  -> 节点 A: Dashen 账号策略
  -> 节点 B: dbskill 内容诊断
  -> 3 轮自我迭代
  -> output/today_plan.md
```

第一版刻意不自动发帖。先把“账号护照被读取、数据被分析、内容被诊断、终稿被输出”这个闭环跑通。

## 快速开始

```powershell
cd C:\Users\R50\bridge-system
python run.py
```

默认输入：

- `passport.txt`
- `data/latest_x.csv`

默认输出：

- `output/YYYY-MM-DD/today_plan.md`
- `output/YYYY-MM-DD/passport_update_suggestion.md`
- `output/latest_today_plan.md`
- `output/latest_passport_update_suggestion.md`

## 今日热点/热词

脚本现在支持两种热点来源：

1. 自动热点：运行时从公开新闻/RSS源抓取。
2. 手动热点：你自己写到 `trends/today_topics.txt`。

一键脚本默认会启用自动热点：

```text
run_bridge.bat
run_bridge_offline.bat
```

自动抓取结果会保存到：

```text
trends/auto_topics_YYYY-MM-DD.txt
```

如果你想补充自己看到的 X 热榜、新闻、校园事件，打开这个文件：

```text
trends/today_topics.txt
```

一行写一个热词，比如：

```text
AI 编程工具更新
大学生实习焦虑
年轻人搞钱
某个正在被讨论的新闻
```

脚本会把自动热点、手动热词和你的昨天/近期 Posts 数据一起用来生成今天的内容包。

注意：自动热点来自公开新闻/RSS源，不是 X 官方热榜。真正接 X Trends 需要 X API 或登录态能力。

## 泛流量雷达

脚本现在有一个独立的泛流量模块：

```text
meme_scout.py
```

一键脚本会自动运行 `--auto-memes`，抓取公开热榜/热搜内容，并按日期和平台保存：

```text
trends/memes/YYYY-MM-DD/
  weibo.json
  baidu.json
  bilibili.json
  google_news.json
  zhihu.json
  all_memes.json
  all_memes.md
  selected_memes.json
  selected_memes.md
```

当前接入源：

- 微博热搜：`https://weibo.com/ajax/side/hotSearch`
- 百度热榜：`https://top.baidu.com/board?tab=realtime`
- B站热搜：`https://api.bilibili.com/x/web-interface/search/square`
- Google News RSS：网络热梗、年轻人、大学生、AI 工具、搞钱相关查询
- 知乎热榜：尝试抓取，遇到 401 会写入空文件和提醒，不影响主流程

`today_plan.md` 会新增两个区域：

- `泛流量雷达`：今天抓到的全网话题、流量分、风险、情绪。
- `泛流量短推弹药库`：基于热梗二创的短推，追求网感和初始分发，不强行贴合账号人设。

单独抓一次：

```powershell
python meme_scout.py
```

接入完整计划：

```powershell
python run.py --auto-import-downloads --auto-trends --auto-memes --llm on --quality strong
```

## Skill 大脑

项目里已经拆出一组本地 Skills：

```text
skills/x-battle-bridge       总入口，串起完整工作流
skills/account-passport      账号护照和长期记忆
skills/x-data-analyzer       X Posts CSV 数据分析
skills/trend-scout           自动热点和选题角度
skills/content-planner       今日内容策略
skills/content-generator     10 条短推、评论区回复、长文框架
skills/dbskill-critic        内容质检和改稿
skills/review-writer         第二天复盘和护照写回
```

这些 Skills 也已复制到：

```text
C:\Users\R50\.codex\skills
```

如果之后使用 Hermes 或其他支持 Skill 的工具，可以优先从 `x-battle-bridge` 作为总入口开始。

## 已融入 Dashen X Battle Plan v2

你给的 `dashen-x-battle-plan-v2.skill` 已解包到：

```text
imported_skills/dashen-x-battle-plan-v2/
```

当前 Python 版已经吸收里面最重要的作战逻辑：

- 自动识别首次基准分析、7 天执行复盘、季度复盘的思路。
- 在报告里加入执行健康分、回复占比、原创内容数量、内容类型拆解。
- 把“总曝光不等于起量”的判断写进 Dashen 节点。
- 把护照写回建议改成“验证结构 / 候选结构 / 明日复盘字段”。
- dbskill 生成内容时会区分主页、评论区、长文预热，不再默认一次发完 10 条。

## 已融入 X 算法权重诊断

项目里新增：

```text
x_algorithm.py
```

它把你提供的 X 推荐算法文章落成了可执行规则。注意：这不是 X 官方实时权重复制品，而是一个面向创作者复盘的近似评分器，用来帮你少看点赞、多看深层动作。

当前会自动计算：

- 深层互动评分：评论、引用、转发、收藏、主页点击、新关注。
- 浅层互动评分：点赞。
- 留存代理分：长帖、清单、SOP、对比、判断标准等更容易让人停留的结构。
- 作者多样性风险：同一天主帖超过 3 条会提醒。
- 回复杠杆：冷启动期建议每天 20-40 条同赛道高质量回复。
- 画像稳定：内容类型是否太散。
- 搜索长尾：主帖是否自然包含 Claude、Cursor、X 算法、SOP 等可搜索实体词。

`today_plan.md` 里会新增：

```text
## X 算法权重诊断
```

同时 Dashen 策略和 dbskill 生成会优先追这些信号：

```text
评论 / 引用 / 收藏 / 主页点击 / 关注 / 停留
```

而不是只追点赞。

## 已融入 0-5000 粉爆款流派诊断

项目里新增：

```text
flow_classifier.py
```

它把你提供的“社区流 vs 自然流”文章落成了发帖决策层：

- 自然引爆帖：写给陌生人，靠图/视频/截图/事件/人物 + 反差/态度 + 疑问启动。
- 社区价值帖：写给同类人，靠教程、清单、SOP、案例拆解、圈层立场、互助入口启动。
- 自然帖看 18-30 小时二次分发，不用 3 小时数据判死刑。
- 社区帖看 1-3 小时集中互动，看收藏、评论、补充、转发。
- 没社区时推荐：60% 自然引爆、25% 价值帖、15% 回复。
- 有小社区时推荐：40% 自然引爆、40% 社区价值、20% 回复。

图片里的最优自然流公式也写进系统了：

```text
周二或周日 8-9点 / 16点 / 19点
50-120字
不带正文外链
带问号
讲一件具体的事 + 一个态度 + 一个疑问
```

`today_plan.md` 里会新增：

```text
## 0-5000 粉爆款流派诊断
```

## 使用自己的数据

```powershell
python run.py --passport passport.txt --csv data/latest_x.csv --output output/today_plan.md
```

CSV 支持常见列名，包括中英文混合：

- 内容：`text`, `tweet`, `content`, `推文内容`, `内容`
- 时间：`date`, `created_at`, `time`, `发布时间`
- 曝光：`impressions`, `曝光`, `展示次数`
- 点赞：`likes`, `like_count`, `点赞`
- 回复：`replies`, `comments`, `回复`
- 转发：`retweets`, `reposts`, `转发`
- 引用：`quotes`, `引用`
- 主页点击：`profile_clicks`, `个人资料点击`
- 新增关注：`new_followers`, `follows`, `新增粉丝`

## 自动导入下载目录里的 CSV

如果你从 X 后台导出了 CSV，不想手动复制到 `data/latest_x.csv`，可以把文件留在下载目录，然后运行：

```powershell
python run.py --auto-import-downloads
```

脚本会在当前用户的 `Downloads` 目录里寻找最新、且列名像 X 数据的 CSV，自动复制到 `data/latest_x.csv`，然后继续生成 `output/today_plan.md`。

如果 X 后台同时给你 `Posts` 和 `Account overview` 两个下载入口，优先下载 `Posts`。`Posts` 是逐条推文数据，包含内容、曝光、点赞、回复等字段；`Account overview` 是账号汇总数据，适合人工看趋势，但不是这个 MVP 的主要输入。

## 一键运行

桌面文件夹里有一个一键脚本：

```text
run_bridge.bat
```

双击后会自动：

1. 从下载目录导入最新 Posts CSV。
2. 生成当天日期目录，例如 `output/2026-05-12/`。
3. 更新两个快捷文件：`latest_today_plan.md` 和 `latest_passport_update_suggestion.md`。
4. 自动打开最新计划和护照建议。

一键脚本使用强制 AI 模式：如果没有配置 API key，会直接提示你先运行 `setup_deepseek.bat`，不会偷偷走离线规则。

当前一键脚本是效果优先配置：

- DeepSeek 默认使用 `deepseek-v4-pro`
- 运行 `--quality strong`
- 自动开启 `--auto-memes`
- 会真实执行：Dashen 策略 1 次 + 内容初稿 1 次 + dbskill 三轮改稿 3 次
- 单次成本会高于普通模式，但内容会更像经过编辑，而不是一次性生成

现在的 `today_plan.md` 会优先输出可执行内容包：10 条短推、1 篇长文框架、评论区使用建议和发布顺序。

也可以指定下载目录：

```powershell
python run.py --auto-import-downloads --downloads-dir C:\Users\R50\Downloads
```

## 可选：接入 LLM

如果你设置了 `OPENAI_API_KEY`，脚本会自动使用 LLM；否则会使用本地规则引擎跑完整流程。

注意：`--llm off` 不是“本地 AI 模型”，只是脚本里的离线规则模板，所以输出会更稳定，但创造力有限。要让短推更像真人、更少重复，建议接入一个 OpenAI-compatible 的在线模型。

```powershell
$env:OPENAI_API_KEY="你的 API key"
$env:OPENAI_MODEL="gpt-4.1-mini"
python run.py --llm auto
```

也可以强制本地规则版：

```powershell
python run.py --llm off
```

也可以接入其他 OpenAI-compatible 模型。脚本读取这三个环境变量：

- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `OPENAI_BASE_URL`

DeepSeek 示例：

```powershell
$env:OPENAI_API_KEY="你的 DeepSeek API key"
$env:OPENAI_BASE_URL="https://api.deepseek.com"
$env:OPENAI_MODEL="deepseek-v4-flash"
python run.py --auto-import-downloads --llm auto
```

质量模式：

```powershell
python run.py --auto-import-downloads --auto-trends --llm on --quality normal
python run.py --auto-import-downloads --auto-trends --llm on --quality strong
```

`normal` 更省钱；`strong` 会多调用几次模型，适合你想要“宁愿多花点钱也要更好效果”的日常生成。

通义千问 / DashScope 示例：

```powershell
$env:OPENAI_API_KEY="你的 DashScope API key"
$env:OPENAI_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:OPENAI_MODEL="qwen-plus"
python run.py --auto-import-downloads --llm auto
```

## 下一步扩展

建议扩展顺序：

1. 先每天手动上传 CSV，观察 `today_plan.md` 是否真的贴合账号。
2. 用 `--auto-import-downloads` 减少手动复制。
3. 加 `feedback.py`，第二天读取新 CSV，把有效结构写回 `passport.txt`。
4. 再接 X API 自动拉数据。
5. 最后才接 PDF 生成、Dify/Coze 工作流、草稿箱推送。
