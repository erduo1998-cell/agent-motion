# Agent Motion

给口播加动画，把一个好效果存成模板，让一句旁白变成一个镜头，或从一个问题拍出整部故事短片。五套流程可以单独用，也可以把做好的模板、声音或镜段交给下一套。用能读本地文件的 AI 助手打开仓库，告诉它你想改哪段画面就能开始。

[安装与快速开始](#安装与快速开始) · [看实际效果](#效果预览) · [纸艺样片](#纸艺长镜头样片) · [全部样片](examples/gallery/README.md) · [English](docs/i18n/README.en.md) · [Español](docs/i18n/README.es.md) · [Français](docs/i18n/README.fr.md) · [日本語](docs/i18n/README.ja.md)

## 选一个项目

模板能让你换字换图，遇到新口播，还是得有人判断这句话该配什么。拆片建库会把这个判断一起存下来。例如一句话在比较两样东西，两个对象并排出现，观众能看清它们差在哪。库里也会记下这种画面能放几个对象、要留多久才能读完。

做下一期时，把原视频和同版字幕交给「口播动效」。Agent 逐段查库，合适就换成你的内容，接回原声。库里没有合适的，能用场景和动作演出来就交给 AI 镜头规划，需要精确显示数字、出处或图表就现做。[跟着五句字幕试一次](examples/series/README.md)

| 项目目录 | 什么时候用 | 能拿到什么 |
| --- | --- | --- |
| [01 · 拆片建库](01-拆片建库/README.md) | 看中一段标题或转场，下期还想用 | 可以换字、换图、再渲染的模板 |
| [02 · 口播动效](02-口播动效/README.md) | 希望讲到哪个词，相应的字和画面就动起来 | 对上原声的镜段和可编辑工程 |
| [03 · AI 镜头生成](03-AI镜头生成/README.md) | 想把旁白中的一个动作演给观众看 | 先看故事板，再生成能剪进视频的镜头 |
| [04 · 故事短片](04-故事短片/README.md) | 想用一部竖屏短片，把一个问题从头讲清楚 | 你确认旁白和每场定帧，团队在 Blender 里搭景、演戏、拍摄，交付带声音和字幕的影片 |
| [05 · 纸艺长镜头](05-纸艺长镜头/README.md) | 已有原声和 SRT，想让镜头连续穿过纸艺微缩场景 | 配原声的长镜头和可编辑三维片根 |

**做整部故事短片前，请先预留时间和额度。** 作者用 AGY 实测，一轮约 **10–12 小时**，约用去 **Gemini Ultra 5x 周额度的 50%**。这是整轮制作的实测用量，具体消耗随片长、场数和返修而变。你也可以先只做选题或旁白。

**用自己的 Agent 拍故事短片。** Claude Code、腾讯 WorkBuddy、Cursor、Gemini CLI、Codex 和 AGY 的开工方法、派工及独审示例见[多 Agent 使用指南](04-故事短片/HOSTS.md)。 如果手里有已审完预演、还未合装的剧集，建议先用旧版交片。切到本版后，首次分段渲染会重建缓存。

## 效果预览

### 纸艺长镜头样片

点开动图可下载完整有声版。

| 黄仁勋事件 · 48 秒 | 比特币与 AI 加密风险 · 46.67 秒 | 艾斯曼播客 · 16 秒 |
| --- | --- | --- |
| [<img src="05-纸艺长镜头/examples/jensen-huang-preview.gif" width="280" alt="纸页翻起，镜头进入黄仁勋事件">](05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="05-纸艺长镜头/examples/bitcoin-preview.gif" width="280" alt="镜头穿过比特币与加密风险的纸艺场景">](05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="05-纸艺长镜头/examples/podcast-preview.gif" width="280" alt="次贷档案、人物与播客道具依序翻起">](05-纸艺长镜头/examples/podcast.mp4) |

[看制作流程](05-纸艺长镜头/README.md)

### 其他样片

点动图看视频。《绿化，看见品质》左边是原片，右边是同一刻加上动效后的画面。

| 拆片建库 · 圆环标题 | 口播动效 · 真人原片与成片 |
| --- | --- |
| [<img src="examples/gallery/orbit-original.gif" width="290" alt="圆点沿轨道转动，标题进场再退场">](01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img src="examples/gallery/greening-compare.gif" width="290" alt="左边是真人讲解，右边跟着讲解展示立体园林">](examples/gallery/greening-compare.mp4) |
| **AI 镜头生成 · 积木小人开会** | **故事短片 · 布达拉宫的“草墙”和“甜墙”** |
| [<img src="examples/gallery/meeting.gif" width="290" alt="积木小人坐在会议桌前，想开口提议">](examples/gallery/meeting-17.mp4) | [<img src="examples/gallery/potala.gif" width="170" alt="从布达拉宫全景走近工匠工作的墙面">](examples/gallery/potala.mp4) |

**从定稿回到原工程。** 这两段都取自作者自己的节目。左边可以换掉原片里“AI 带来的不一定只有效率”这组题字，调整它怎样出现、停多久，前面的四职业快切以成片保留。右边可以改 P、D、S、A 四张卡上的字，再把它们排成环。点动图看当期定稿，点下方工程链接自己动手改。

| 《AI 带来的不只是提效》 | 《PDSA 循环》 |
| --- | --- |
| [<img src="examples/originals/ai-beyond-efficiency/preview.gif" width="290" alt="《AI 带来的不只是提效》定稿画面">](examples/originals/ai-beyond-efficiency/preview.mp4) | [<img src="examples/originals/pdsa-cycle/preview.gif" width="290" alt="《PDSA 循环》定稿画面">](examples/originals/pdsa-cycle/preview.mp4) |
| [看定稿](examples/originals/ai-beyond-efficiency/preview.mp4) · [工程文件和用法](examples/originals/ai-beyond-efficiency/README.md) | [看定稿](examples/originals/pdsa-cycle/preview.mp4) · [工程文件和用法](examples/originals/pdsa-cycle/README.md) |

## 安装与快速开始

**Windows 和 Linux 用户**请用自己电脑上的编程 Agent 打开本仓库，由它完成本机适配。它会按你选的流程检查软件、处理安装报错，再跑一个小样验证。可以直接复制[给编程 Agent 的开工说明](docs/getting-started.md#在-windows-或-linux-上开始)。

### 1. 获取项目

先装好 [Node.js](https://nodejs.org/) 22 或更新版本。有 Git 可以在终端复制下面三行。如果从仓库页面选 **Code → Download ZIP**，解压后在文件夹里打开终端，直接运行第三行。

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

看到“拆片建库、口播动效、AI 镜头生成、故事短片、纸艺长镜头”就说明打开了正确的目录。只想看样片，解压后直接双击 `examples/gallery/index.html` 即可。

### 2. 选择流程，准备工具

用 Agent 打开整个文件夹，它会按你的描述选择流程。如果希望在项目的 Skill 列表里点名调用，可以复制下表中想用的那条命令，然后在这个项目里开启新的 Agent 会话。

| 我想做什么 | 在仓库目录里运行 | 接下来怎么做 |
| --- | --- | --- |
| 把喜欢的效果存成模板 | `node scripts/workflows.mjs enable template-library` | 用 Python 将模板入库，再换字试播。[入库和渲染命令](01-拆片建库/BACKENDS.md) |
| 给口播配动画 | `node scripts/workflows.mjs enable talk-motion` | 可以先打开上面的定稿和工程说明。做真人抠像、导出视频时，按下方命令准备工具。 |
| 从故事板生成镜头 | `node scripts/workflows.mjs enable ai-shots` | 先在本地试故事板。决定生成时再接自己的服务账户并确认费用。[配置和试跑命令](03-AI镜头生成/BACKENDS.md) |
| 从一个选题做整部短片 | `node scripts/workflows.mjs enable story-film` | 告诉 Agent 你想讲清哪个问题，先看选题与稿子。[故事短片用法](04-故事短片/README.md) |
| 把一段配音做成纸艺长镜头 | `node scripts/workflows.mjs enable paperstage` | 用当前 Agent 可用的生图方式，按完整 SRT 安排翻页。[纸艺长镜头用法](05-纸艺长镜头/README.md) |

**做真人口播**，首次联网运行一次完整安装。它会安装项目依赖、浏览器、视频工具和人物抠像模型，最后用一小段画面检查环境，并启用本项目的四个口播岗位。在新的 Agent 会话里打开原视频和同版字幕即可开始。macOS 也可以双击 `start.command`，Windows 可以双击 `start.bat`。

```sh
npm run onboard
```

**手动安装**时，用下面的命令安装项目锁定的 Node.js 依赖。浏览器、视频工具和抠像环境可按[口播工具说明](02-口播动效/BACKENDS.md)准备。

```sh
npm ci
```

[各流程所需工具和配置](docs/getting-started.md)

### 3. 打开样片，找到工程

在仓库目录启动预览。

```sh
npm run serve
```

在浏览器打开 `http://127.0.0.1:8793/examples/gallery/`。在口播动效区选择《AI 带来的不只是提效》或《PDSA 循环》，即可播放定稿。两个工程的用法见上方样片下的链接。关掉预览时，在终端按 Ctrl+C。

要用自己的口播，把视频和对应的字幕（SRT）放在同一文件夹，用 Agent 打开仓库，告诉它素材在哪。比如这样说。

> 保留我的原声。讲到“检查结果”时，让这四个字跟着声音出现。先给我看这一段，再给我能继续改的工程。

## 怎样把两套流程连起来

用下面这句话开工也可以。

> 给我这段口播逐句选画面。查能换成我内容的模板，每句说清为什么选它。合适的换好并接回原声，需要演出来或现做的也标出来。

[查看圆环、对照、数字三个可换内容的工程](01-拆片建库/README.md) · [直接试五句字幕](examples/series/README.md)

<details>
<summary>展开四张流程图</summary>

**拆片建库**

![对照原话和画面，记下搭配理由，再把模板存进库](docs/flows/template-library.png)

**口播动效**

![读原话查库，决定套用、生成或现做，再接回原声](docs/flows/talk-motion.png)

**AI 镜头生成**

![从字幕选镜头，画故事板，再生成视频](docs/flows/ai-shots.png)

**故事短片**

![用旁白、布景、角色和镜头讲完一个故事](docs/flows/story-film.png)

</details>

[22 个 Skill 和各自的分工](docs/skills.md) · [添加新流程](.github/CONTRIBUTING.md) · [项目许可](LICENSE) · [商用说明](docs/COMMERCIAL-LICENSE.md)

项目自有代码、文档和指定模板按非商业许可开放，商用需另行授权。放映室里的影片供观看，字体等第三方材料按各自的许可使用。[材料说明](THIRD_PARTY_NOTICES.md)
