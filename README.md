# Agent Motion　·　Studio

**把录音、录屏和想讲的事交给 Agent，拿回有字幕和无字幕两版成片。**

[English](docs/i18n/README.en.md)　/　[Español](docs/i18n/README.es.md)　/　[Français](docs/i18n/README.fr.md)　/　[日本語](docs/i18n/README.ja.md)

[![《回声》九秒中的三个片段。圆点激起波纹，逐渐显出字形，声音变成一条波形。](docs/studio/echo.gif)](docs/studio/echo.mp4)

[《回声》全片 · 9 秒无声](docs/studio/echo.mp4)　 ·　[下载 Studio · 3.4 MiB](downloads/studio.zip?raw=1)　 ·　[按需选装](#专项工作流)

## 安装与快速开始

正式制作必须使用 **6.3 Astra 持续模式**，按作者经验，3 分钟成片大约需要 1 小时。

1. 新建本地文件夹，例如 **我的视频制作**。
2. 用能读写本机文件、运行命令的 Agent 打开这个文件夹，**新开一个会话**。
3. 复制下面整段话发给它。用自己的项目名替换「我的视频制作」，网址已经写在里面。

```text
请把 Agent Motion 的完整视频制作工作区 Studio 配置到我当前打开的「我的视频制作」项目里。
仓库地址是 https://github.com/erduo1998-cell/agent-motion
请按仓库的安装指南只安装 Studio，保留已有文件，不下载其他工作流或样片包。
检查本机环境，补齐项目依赖，给我看四款字幕实样，再问我配乐、字幕和混音偏好。
保存我的选择，跑一次自检，告诉我素材放在哪里。等我交第一期素材再开始制作。
```

[给 Agent 的安装指南](docs/getting-started.md) · [查看安装器](install.py)　只需下载 Studio 和缺少的依赖，无需克隆仓库。

**第一次选好，以后直接给素材。** 你可以提供配乐参考、让 Agent 选曲、每期自己指定，或不用配乐。混音可选均衡、人声优先、电影感。字幕样张用你电脑上的字体生成，选择保存在这个项目里。

<details>
<summary>看一台 Mac 上实际生成的四款字幕</summary>

![同一句旁白在深浅底色上的四款字幕](docs/studio/subtitles.png)

</details>

## 做第一期

开拍前确认会话已选 **6.3 Astra**，并开启 **持续模式**。安装器不会替你切换模型或会话模式。

把录音、录屏或实拍放进 `素材/第一期/`，回到这个项目，告诉 Agent 你想让观众看懂什么。

> 这一期讲怎么选模型。请用我的录音和录屏，把选中型号、看到结果的过程讲清楚。画面和节奏由你设计，交有字幕和无字幕两版。

你可以从一条录音开始。Agent 按实声安排节奏，决定哪里用真实操作、哪里用动画、哪里让观众多看两秒。原件保留，工程和成片按期放在 `work/`。

### 给设计留出空间

Studio 的目标是尽量保留 **6.3 Astra 的设计能力**。为自己的项目添加长期规则时，请谨慎。比如这期用快切表现紧张，下期拍教程，观众可能需要看清鼠标点了哪个选项。把这期的选择留在这期，日后遇到相似的内容，再看当时为什么这样剪。

[导演如何做决定](Studio/流程/导演.md) · [字形与动态文字](Studio/流程/字形与动态文字.md) · [剪辑与声音](Studio/流程/剪辑与声音.md) · [真实返修记录](Studio/案例/索引.md) · [交片检查](Studio/流程/检查与交付.md)

工作区包含工具、案例定位和 1,212 份去重后的历史源码及制作资料阅读副本。历史视频、商业音效、原配乐、字体与完整 4K 工程不随包安装。[查看案例范围](Studio/案例/案例导航.md)

---

<a id="选一个项目"></a>
<a id="效果预览"></a>

## 专项工作流

**五套流程都能单独下载。** 只在需要某项能力时选一套，解压到 Studio 之外，单独打开。原来的项目仍可沿用原路径。只想看看效果，直接进[样片放映室](examples/gallery/README.md)。

| 你想做的事 | 看示例 | 单独下载 |
| --- | --- | --- |
| 把喜欢的转场存成可换字的模板 | [拆片建库](#把喜欢的动效存成模板) | [01 · 模板](downloads/template-library.zip?raw=1) |
| 让图解跟着一段讲话走 | [口播动效](#给口播加包装) | [02 · 口播](downloads/talk-motion.zip?raw=1) |
| 给一句旁白补个镜头 | [AI 镜头生成](#只补一段镜头) | [03 · 补镜](downloads/ai-shots.zip?raw=1) |
| 从一个问题拍出竖屏故事 | [故事短片](#从选题拍完整故事短片) | [04 · 故事](downloads/story-film.zip?raw=1) |
| 把配音做成立体纸景 | [纸艺长镜头](#纸艺长镜头样片) | [05 · 纸艺](downloads/paperstage.zip?raw=1) |

[让 Agent 帮你选装](docs/getting-started.md#单独安装一套专项工作流) · [查看所有流程图](#流程图) · [打开两个作者原工程](#从定稿回到原工程)

### 给口播加包装

| 《绿化，看见品质》 · 左原片，右成片 | [开始做口播动效 →](02-口播动效/README.md) |
| :---: | :--- |
| [<img src="examples/gallery/greening-compare.gif" width="380" alt="左侧原片，右侧从真人切到立体园林">](examples/gallery/greening-compare.mp4) | **听到园林布局时，画面从讲解者切进模型。**<br><br>带原视频或配音和同版字幕（SRT），拿回对准原声的镜段和可编辑工程。只有字幕也能先看方案。<br><br>可在本地独立制作，无需先建库或付费生成。<br><br>[看 60 秒对比 · 人脸模糊、静音](examples/gallery/greening-compare.mp4) |

> 参考《绿化，看见品质》，只在我讲到布局时从真人切到立体示意图，按原声逐处展示，再切回真人，交这一段和可编辑工程。

#### 从定稿回到原工程

两段都取自作者的节目。工程附 Apple Silicon Mac 重渲命令。

| 《AI 带来的不只是提效》 | 《PDSA 循环》 |
| --- | --- |
| [<img src="examples/originals/ai-beyond-efficiency/preview.gif" width="290" alt="《AI 带来的不只是提效》定稿画面">](examples/originals/ai-beyond-efficiency/preview.mp4) | [<img src="examples/originals/pdsa-cycle/preview.gif" width="290" alt="《PDSA 循环》定稿画面">](examples/originals/pdsa-cycle/preview.mp4) |
| [看成片](examples/originals/ai-beyond-efficiency/preview.mp4) · [打开工程](examples/originals/ai-beyond-efficiency/README.md) | [看成片](examples/originals/pdsa-cycle/preview.mp4) · [打开工程](examples/originals/pdsa-cycle/README.md) |
| 前 12.9 秒快切可整段换，后半段能改题字和粒子。 | 10.03 秒净镜头，四张字母卡、运镜和合环动作都能改。 |

### 把喜欢的动效存成模板

| 圆环标题 · 原版 2 秒 | 同一工程 · 换材 2.5 秒 |
| --- | --- |
| [<img src="examples/gallery/orbit-original.gif" width="360" alt="圆点绕行，标题进场">](01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img src="examples/gallery/orbit-changed.gif" width="360" alt="换标题、颜色和停留时间，沿用原轨道">](01-拆片建库/examples/pulse-card/previews/replacement.mp4) |

[开始拆片建库 →](01-拆片建库/README.md) · [打开圆环工程](01-拆片建库/examples/pulse-card/) · [看换材版](01-拆片建库/examples/pulse-card/previews/replacement.mp4)

带有权使用的参考片段和原话，或自己的定稿工程。交付可换字换图的模板、适用条件和两版预览。随包练习能在本地完成，参考片研究权和分发权分开核对。

> 把这段参考片里的圆环标题存成模板，保留进退场，换成“下一站”给我看两版。

### 只补一段镜头

| 同一张会议桌 · 提案要不要说出口 | 同一组角色 · 整理一桌文件 |
| --- | --- |
| [<img src="examples/gallery/meeting.gif" width="280" alt="积木小人在会议桌前犹豫">](examples/gallery/meeting-17.mp4) | [<img src="examples/gallery/model-work.gif" width="280" alt="两位积木小人整理文件">](examples/gallery/model-work.mp4) |

[开始做 AI 补镜 →](03-AI镜头生成/README.md) · [看六段无声镜头](examples/gallery/README.md#ai-镜头生成) · [试纸桥故事板](03-AI镜头生成/examples/paper-bridge/art/S01-board.png)

给同版字幕，圈出一句话，告诉 Agent 谁在做什么。可只拿镜头单或故事板。规划和编译在本地完成，付费生图和视频生成分别授权。批准镜头版本和预算后才提交，交回独立视频和裁点。

> 参考会议桌样片，只给我圈出的这句补一镜，用积木小人演出开口前的犹豫，先交四格故事板，不提交生成。

### 从选题拍完整故事短片

| [布达拉宫的“草墙”和“甜墙” · 2 分 54 秒](examples/gallery/potala.mp4) | [应县木塔 · 2 分 45 秒](examples/gallery/pagoda.mp4) | [伦敦邮政铁路 · 17 秒节选](examples/gallery/mail-rail.mp4) |
| :---: | :---: | :---: |
| [<img src="examples/gallery/potala.gif" width="176" alt="从红宫走到工匠砌墙的现场">](examples/gallery/potala.mp4) | [<img src="examples/gallery/pagoda.gif" width="176" alt="走进木塔内部">](examples/gallery/pagoda.mp4) | [<img src="examples/gallery/mail-rail.gif" width="176" alt="一封信穿过折纸邮局">](examples/gallery/mail-rail.mp4) |

[开始做故事短片 →](04-故事短片/README.md) · [用自己的 Agent 安排制作和独审](04-故事短片/HOSTS.md)

带一个想讲清的问题。你确认旁白和每场定帧，团队按实声字幕分场，在 Blender 搭景拍摄，交有声短片、双语字幕和工程。可以只做到旁白。可用授权录音，付费配音需另有授权。

**整集用量**　作者在 macOS 上用 AGY 实测，完整一轮约 **10–12 小时**，约用去 **Gemini Ultra 5x 周额度的 50%**。片长、场数和返修会影响用量。已审预演的旧集建议先交片再升级，首次分段渲染会重建缓存。

> 拍一部竖屏故事短片，讲清布达拉宫的墙怎么砌，沿用纸艺布景，先给我审旁白和出处，定帧确认后再做动画。

### 纸艺长镜头样片

点开动图可下载完整有声版。

| 黄仁勋事件 · 48 秒 | 比特币与 AI 加密风险 · 46.67 秒 | 艾斯曼播客 · 16 秒 |
| --- | --- | --- |
| [<img src="05-纸艺长镜头/examples/jensen-huang-preview.gif" width="230" alt="纸页翻起，镜头进入黄仁勋事件">](05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="05-纸艺长镜头/examples/bitcoin-preview.gif" width="230" alt="镜头穿过比特币与加密风险的纸艺场景">](05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="05-纸艺长镜头/examples/podcast-preview.gif" width="230" alt="次贷档案、人物与播客道具依序翻起">](05-纸艺长镜头/examples/podcast.mp4) |

[开始做纸艺长镜头 →](05-纸艺长镜头/README.md) · [看三段有声完整版](05-纸艺长镜头/examples/README.md)

带不超过 60 秒的配音和同版 SRT，让镜头穿过随旁白展开的纸景。拿回原声 MP4 和可编辑三维工程。生图只用获授权的方式和预算，也可以先拿提示词，自己交回图片。

> 用这段配音和同版 SRT 做纸艺长镜头，保留原声，镜头连续穿过翻起的纸景，交成片和可编辑工程。

<a id="流程图"></a>

## 怎样把两套流程连起来

你选定组合和时窗后，Agent 在这个范围内自行安排画面。找参考只给候选。已指定的模板、画风和已审镜段会沿用，增加工艺、改变风格或产生额外费用要先取得你的同意。

> 只给第一句套用 pulse-card 1.1.0，第四句用同一配色规划补镜，先交镜头单。其他句保留原片，不提交生成。

[试同一份字幕的独立、参考、指定和组合用法](examples/series/README.md)

<details>
<summary>按效果看流程图与实景</summary>

**[口播动效](02-口播动效/README.md)** · 原声词点 → 真人与图解 → 动画与回切 → 核对声音。下图展示同时选了模板和补镜的组合用法。

![口播组合示意](docs/flows/talk-motion.png)

**[拆片建库](01-拆片建库/README.md)**

![对照原话和画面，记下搭配理由，再把模板存进库](docs/flows/template-library.png)

**[AI 镜头生成](03-AI镜头生成/README.md)**

![从字幕选镜头，画故事板，获准后生成视频](docs/flows/ai-shots.png)

**[故事短片](04-故事短片/README.md)**

![用旁白、布景、角色和镜头讲完一个故事](docs/flows/story-film.png)

**[纸艺长镜头](05-纸艺长镜头/README.md)** · 原声与 SRT → 分件取材 → 立体布景 → 连续运镜与导出

![纸页展开的前景、主景和焦外层次](05-纸艺长镜头/skills/paperstage/references/examples/spatial-readings.jpg)

</details>

[22 个 Skill 和各自的分工](docs/skills.md) · [添加新流程](.github/CONTRIBUTING.md) · [项目许可](LICENSE) · [商用说明](docs/COMMERCIAL-LICENSE.md)

项目自有代码、文档和指定模板按非商业许可开放，商用需另行授权。放映室里的影片供观看，字体等第三方材料按各自的许可使用。[材料说明](THIRD_PARTY_NOTICES.md)
