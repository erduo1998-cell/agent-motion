# 从你想做的那件事开始

下载并解压仓库，在能读本地文件的 Agent 里打开整个文件夹。说“先给我看样片”或直接描述想改哪句话。想用已有工程，可先看[《AI 带来的不只是提效》](../examples/originals/ai-beyond-efficiency/README.md)和[《PDSA 循环》](../examples/originals/pdsa-cycle/README.md)，各自的说明都从对应的定稿和制作文件讲起。

**做整部故事短片前。** 作者用 AGY 实测，一轮约 10–12 小时，约占 Gemini Ultra 5x 周额度的 50%。先做选题或旁白也可以，片长与返修会影响整轮用量。

| 想做什么 | 第一次需要的工具 |
|---|---|
| 保存和查找包装模板 | Python。渲染随仓的圆环例子还需 Pillow、FFmpeg 和 ffprobe。[实际命令](../01-拆片建库/BACKENDS.md) |
| 做口播动效 | 用现有 Agent 读你的字幕并逐段查库。[试离线匹配](../examples/series/README.md)只需 Python。用浏览器打开放映室即可看定稿。做自己的真人口播时，用 Node.js 22+ 准备 Chromium、FFmpeg 和抠像工具。[安装和检查命令](../02-口播动效/BACKENDS.md) |
| 生成视频镜头 | 把口播拆成场景和故事板可以在本地进行。真正生成视频时，使用你自己的服务账户和预算。[生成接入](../03-AI镜头生成/BACKENDS.md) |
| 从一个问题做故事短片 | 先按[Claude Code、WorkBuddy 等工具的开工说明](../04-故事短片/HOSTS.md)建立独立岗位会话。用 Blender 搭景拍摄，FFmpeg 合装。声音用本人有权使用的整轨录音，或接自己的 MiniMax 语音服务。[准备制作工具](../04-故事短片/BACKENDS.md) |
| 用配音和 SRT 做纸艺长镜头 | Python 3.11+、Chromium、FFmpeg，按当前宿主能力选择生图路径。[Paperstage 安装与使用](../05-纸艺长镜头/README.md) |

已有口播工程可继续用旧入口。Node.js 22+ 下运行 `node scripts/bootstrap.mjs --plan` 能先看要装什么。`npm run onboard` 安装口播、抠像和渲染所需的工具，并启用口播画面设计、动效素材制作、动效制作、动效配声四个岗位。其他流程按上表选择。云端账户、API 凭据与个人素材在你自己的机器上配置。

## 在 Windows 或 Linux 上开始

本机适配由你自己的编程 Agent 操作。在电脑上用它打开解压后的整个仓库，把下面这段话发给它。

> 我要用 Agent Motion 做【填写流程】。请检查我这台电脑的系统、处理器和这套流程需要的软件，按仓库说明安装。遇到路径、系统依赖或权限报错，请根据实际报错修好。用随仓示例跑通我选的流程，告诉我结果保存在哪里。先用本地示例验证，付费镜头留到我确认后再生成。

例如，要做真人口播，让 Agent 在仓库目录运行下面三条命令。第一条安装工具并检查抠像；第二条运行测试；第三条用浏览器画一段动画并导出视频。

```sh
npm run onboard
npm test
npm run smoke
```

有些作者工程用到了 Apple Silicon 上的 Metal。要在 Windows 或 Linux 改做这类案例，请让 Agent 查看该工程说明，确认本机可用的渲染方式和需要移植的部分。

## 让 Agent 找到某个岗位

在仓库根目录使用以下命令。第一条展示五套可用流程，第二条显示选中流程的岗位和入口；这两条只读。第三条供希望通过宿主 Skill 列表点名岗位的人使用，它只在本仓库的 `.agents/skills/` 增加所选包的发现入口。新会话打开这个项目后即可按宿主支持的方式选择。根 AGENTS 可以直接加载本地工艺，无须先启用入口。

```sh
node scripts/workflows.mjs list
node scripts/workflows.mjs show talk-motion
node scripts/workflows.mjs enable talk-motion
```

自己的原片、字幕、配音和导出放在你选择的工作目录。作画面方案时逐段按话的意思查库。套用项核对原声和回切，库中没有合适项时按画面任务交“补镜设计”或本期现做。想用旁白讲完整故事，可从[故事短片](../04-故事短片/README.md)开始；已有定稿旁白、录音或字幕的，一并交给导演核对。
