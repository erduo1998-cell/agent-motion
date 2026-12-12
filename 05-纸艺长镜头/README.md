# Paperstage · 纸艺长镜头

[作品展厅](../README.md) · [看同类样片](../examples/gallery/README.md#纸艺长镜头) · [工具与安装](../docs/getting-started.md)

最长 60 秒的原声和同版 SRT → 连续纸景、有声 MP4 和三维工程。付费生图先核预算，未授权时可先交提示词。

打开仓库，把这句话发给 Agent，按需换成你的内容。

> 用这段配音和同版 SRT 做纸艺长镜头，保留原声，镜头连续穿过翻起的纸景，交成片和可编辑工程。

已有原声和同版 SRT 时，用一条连续镜头穿过纸艺微缩场景。镜头从整期信息底版下潜，沿 S 形快穿，按口播翻起纸页，在可读位置减速，带着原声继续向前。最长一分钟，交付 MP4 和可以继续改的三维片根。[三期样片](examples/README.md)

## 开始

在 Agent Motion 根目录，可以启用本项目的 Skill 入口。

```sh
node scripts/workflows.mjs enable paperstage
```

也可以复制 [skills/paperstage](skills/paperstage/SKILL.md) 整个目录到宿主支持的 Skills 位置，或者在能读文件的 Agent 里直接打开 [SKILL.md](skills/paperstage/SKILL.md)。如果使用独立 Skill 目录，可从 Agent Motion 的放映室观看三个参考案例。

需要 Python 3.11+、FFmpeg 和 ffprobe，以及可运行 WebGL 的 Chrome 或 Playwright Chromium。建议使用 Node.js 22+，建片时能立即检查机位时窗。先进入 `skills/paperstage` 目录。Windows 环境可将 `python` 换成 `py -3`。Ubuntu 可以给 Playwright 的安装命令加 `--with-deps` 安装系统依赖。

```sh
python -m venv .venv
# 激活本机 .venv 后继续
python -m pip install -r requirements.txt
python -m playwright install chromium
ffmpeg -version
ffprobe -version
```

把自己的配音和 SRT 放在同一工作目录，然后给 Agent 发一句。

> 用 Paperstage 制作这段口播，保持原声与字幕时间。先检查你能用的生图方式，按 Skill 的开场、纸艺和连续镜头规则执行，交可编辑片根和正式成片。

## 生图按当前工具能力选择

| 当前能用什么 | 制作方式 |
| --- | --- |
| 原生生图可以传参考图并保存原件 | 优先用已获授权且预算允许的宿主工具。 |
| 有电脑或浏览器控制，可登录现有生图网站并下载 | 在授权与额度内委派美术岗通过网页出图。Google Flow 是已实测的接入。 |
| 当前会话无法生图或下载原件 | Agent 整理每件提示词、风格参考、生成清单和回传文件名。你生图并把原件交回，Agent 接着制作。 |

依此适配能读本地工程的 Codex、豆包、WorkBuddy、Claude Code、Gemini／AGY 及云端 Agent。云端需要可以交接文件，正式渲染可由具备依赖的本地机器完成。 素材登记后可直接精修最终 PNG，原来的导出命令继续使用。是否有原生生图或浏览器权限，以当前会话实际工具为准。[三条路径的交接命令](skills/paperstage/references/asset-direction.md)

## 在剪辑中使用

记下取用的 SRT 时窗、最终帧率、交片路径和是否随片带原声。已有整集原声时，剪辑中按同一时窗贴画面，并避免重复叠加配音。

## 从原声到纸景

原声与同版字幕 → 按词点安排翻页 → 分件取材 → 对齐景深和机位 → 带原声导出

![近景纸件、主体与后景的层次](skills/paperstage/references/examples/spatial-readings.jpg)
