# 将 Studio 安装到自己的项目

## 把仓库网址交给 Agent

在电脑上新建并打开项目文件夹，开一个新会话，发下面整段话，项目名按需替换。

```text
请把 Agent Motion 的完整视频制作工作区 Studio 配置到我当前打开的「我的视频制作」项目里。
仓库地址是 https://github.com/erduo1998-cell/agent-motion
请按仓库的安装指南只安装 Studio，保留已有文件，不下载其他工作流或样片包。
检查本机环境，补齐项目依赖，给我看四款字幕实样，再问我配乐、字幕和混音偏好。
保存我的选择，跑一次自检，告诉我素材放在哪里。等我交第一期素材再开始制作。
```

## Agent 执行安装

1. 确认目标是用户当前的本地项目。检查 Python 3.10+、FFmpeg、ffprobe 和中文字体，系统组件缺失时按[首次使用](../Studio/首次使用.md)办理。已有 Studio 时先核对本地版本，优先在项目里继续配置。
2. **只取 [install.py](https://raw.githubusercontent.com/erduo1998-cell/agent-motion/main/install.py)**，读过脚本后用下方命令执行。它校验并展开 `downloads/studio.zip` 到当前项目根目录。不要克隆仓库、用 GitHub 的 Download ZIP、安装全局 Skill 或运行其他流程。下载失败留在这条路径排查。
3. 读取安装后项目自己的 `AGENTS.md` 和 `首次使用.md`。展示 `.runtime/字幕对照.png`，收集并保存偏好，用项目解释器跑自检。告诉创作者素材目录和本次验证结果。只委托安装时到此结束。制作前核实 6.3 Astra 持续模式，预告 3 分钟成片约 1 小时。

在目标文件夹里运行，脚本另存到临时目录，命令中的点代表当前项目。macOS / Linux 例如：

```sh
tmp="$(mktemp -d)"
curl -fsSL https://raw.githubusercontent.com/erduo1998-cell/agent-motion/main/install.py -o "$tmp/install.py"
python3 -B "$tmp/install.py" --target .
```

Windows PowerShell 可用：

```powershell
$installer = Join-Path ([System.IO.Path]::GetTempPath()) ("agent-motion-" + [guid]::NewGuid() + ".py")
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/erduo1998-cell/agent-motion/main/install.py" -OutFile $installer
py -3 -B $installer --target .
```

**本地分包方式**　已取得源码时，在源码仓根目录运行 `python3 -B install.py --from-dir downloads --target "../我的视频制作"`。双击 `start.command`、`start.bat` 或运行 `npm run onboard` 时，默认在源码仓旁创建 `Agent Motion Studio`。仅手动下载 [studio.zip](../downloads/studio.zip?raw=1) 也可以，解压后把含有 `启动.py` 的目录作为项目根，执行 `python3 -B 启动.py --install`。已有同名不同内容的文件时，保留原文件，先解决冲突。需要离线部署文件时与本地分包一起使用 `--files-only`。

## 单独安装一套专项工作流

只在用户点名时选装。用上面取得的安装器和单独的目标路径。例如在 Studio 项目中要求“只帮我装口播动效，放在旁边的口播项目”。从当前项目运行：

```sh
python3 -B "$tmp/install.py" --workflow talk-motion --target "../口播项目"
```

| 选装标识 | 工作流 |
| --- | --- |
| `template-library` | 拆片建库 |
| `talk-motion` | 口播动效 |
| `ai-shots` | AI 镜头生成 |
| `story-film` | 故事短片 |
| `paperstage` | 纸艺长镜头 |

每次只取一个包，随后在新目录打开会话，按它的 README 和 AGENTS 配置所需的工具。全仓开发者可在源码仓里继续使用文末的 Node 命令。

## 选一件要做的事

这五套流程都能直接开工。你定效果、风格、时窗和交件，Agent 自己设计、制作、检查和返修。只有明确选择时才组合。查到模板只供参考，指定版本会沿用。换风格、跨工艺或新增费用须先获准。

| 想要的效果 | 样片 | 复制给 Agent |
| --- | --- | --- |
| [给口播加包装](../02-口播动效/README.md) | [看片](../examples/gallery/greening-compare.mp4) | 参考《绿化，看见品质》，只在我讲到布局时从真人切到立体示意图，按原声逐处展示，再切回真人，交这一段和可编辑工程。 |
| [把喜欢的动效存成模板](../01-拆片建库/README.md) | [看片](../01-拆片建库/examples/pulse-card/previews/replacement.mp4) | 把这段参考片里的圆环标题存成模板，保留进退场，换成“下一站”给我看两版。 |
| [只补一段镜头](../03-AI镜头生成/README.md) | [看片](../examples/gallery/meeting-17.mp4) | 参考会议桌样片，只给我圈出的这句补一镜，用积木小人演出开口前的犹豫，先交四格故事板，不提交生成。 |
| [从选题拍完整故事短片](../04-故事短片/README.md) | [看片](../examples/gallery/potala.mp4) | 拍一部竖屏故事短片，讲清布达拉宫的墙怎么砌，沿用纸艺布景，先给我审旁白和出处，定帧确认后再做动画。 |
| [把配音做成纸艺长镜头](../05-纸艺长镜头/README.md) | [看片](../05-纸艺长镜头/examples/podcast.mp4) | 用这段配音和同版 SRT 做纸艺长镜头，保留原声，镜头连续穿过翻起的纸景，交成片和可编辑工程。 |

## 按需准备工具

**做整部故事短片前。** 作者用 AGY 实测，一轮约 10–12 小时，约占 Gemini Ultra 5x 周额度的 50%。先做选题或旁白也可以，片长与返修会影响整轮用量。

| 想做什么 | 第一次需要的工具 |
|---|---|
| 保存和查找包装模板 | Python。渲染随仓的圆环例子还需 Pillow、FFmpeg 和 ffprobe。[实际命令](../01-拆片建库/BACKENDS.md) |
| 做口播动效 | 按你的风格和时窗跟原声做文字和图解，无需模板库。[可选的离线对照练习](../examples/series/README.md)只需 Python。用浏览器打开放映室即可看定稿。做自己的真人口播时，用 Node.js 22+ 准备 Chromium、FFmpeg 和抠像工具。[安装和检查命令](../02-口播动效/BACKENDS.md) |
| 生成视频镜头 | 把口播拆成场景和故事板可以在本地进行。真正生成视频时，使用你自己的服务账户和预算。[生成接入](../03-AI镜头生成/BACKENDS.md) |
| 从一个问题做故事短片 | 先按[Claude Code、WorkBuddy 等工具的开工说明](../04-故事短片/HOSTS.md)建立独立岗位会话。用 Blender 搭景拍摄，FFmpeg 合装。声音用本人有权使用的整轨录音，或在授权预算内接自己的 MiniMax 语音服务。[准备制作工具](../04-故事短片/BACKENDS.md) |
| 用配音和 SRT 做纸艺长镜头 | Python 3.11+、Chromium、FFmpeg，按授权和预算选择生图路径，也可自行交回图片。[Paperstage 安装与使用](../05-纸艺长镜头/README.md) |

已有口播工程可继续用旧入口。Node.js 22+ 下运行 `node scripts/bootstrap.mjs --plan` 能先看要装什么。`npm run onboard:talk` 安装口播、抠像和渲染所需的工具，并启用口播画面设计、动效素材制作、动效制作、动效配声四个岗位。其他流程按上表选择。云端账户、API 凭据与个人素材在你自己的机器上配置。

## 在 Windows 或 Linux 上开始

Studio 的首次配置请按上方步骤执行。以下说明仅适用于已选择的专项流程。打开单独解压的流程包，把下面这段话发给编程 Agent。

> 我要用 Agent Motion 做【填写流程】。请检查我这台电脑的系统、处理器和这套流程需要的软件，按仓库说明安装。遇到路径、系统依赖或权限报错，请根据实际报错修好。用随仓示例跑通我选的流程，告诉我结果保存在哪里。先用本地示例验证，付费镜头留到我确认后再生成。

只有选择了真人抠像时，才在口播包根目录准备工具并测试。

```sh
npm run onboard:talk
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

自己的原片、字幕、配音和导出放在你选择的工作目录。旧项目的 `enable` 可更新原工具生成的岗位简介，遇到自定义同名入口会停止并保留文件。目录数字用于路径兼容。`show` 和 `enable` 都支持流程标识、中文名或上表中的效果名。
