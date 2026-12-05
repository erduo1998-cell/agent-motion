# 从你想做的那件事开始

下载并解压仓库，在能读本地文件的 Agent 里打开整个文件夹。说“先给我看样片”或直接描述想改哪句话。单看两套可编辑工程可以用普通浏览器打开各自的网页，不用下载影片生成模型。

| 想做什么 | 第一次需要的工具 |
|---|---|
| 保存和查找包装模板 | Python。渲染随仓的圆环例子还需 Pillow、FFmpeg 和 ffprobe。[实际命令](../workflows/template-library/BACKENDS.md) |
| 做口播动效 | 用浏览器打开示例。要导出视频，使用 Node.js 22+、项目内锁定的依赖、Chromium、FFmpeg。[实际命令](../workflows/talk-motion/BACKENDS.md) |
| 生成视频镜头 | 把口播拆成场景和故事板可以在本地进行。真正生成视频时，使用你自己的服务账户和预算。[生成接入](../workflows/ai-shots/BACKENDS.md) |

已有口播工程可继续用旧入口。Node.js 22+ 下运行 `node scripts/bootstrap.mjs --plan` 能先看要装什么。`npm run onboard` 执行旧口播工具链的完整安装，含抠像所需的独立环境。其他流程按上表选择。云端账户、API 凭据与个人素材在你自己的机器上配置。

## 让 Agent 找到某个岗位

在仓库根目录使用以下命令。第一条展示三套可用流程，第二条显示选中流程的岗位和入口；这两条只读。第三条供希望通过宿主 Skill 列表点名岗位的人使用，它只在本仓库的 `.agents/skills/` 增加所选包的发现入口。新会话打开这个项目后即可按宿主支持的方式选择。根 AGENTS 可以直接加载本地工艺，无须先启用入口。

```sh
node scripts/workflows.mjs list
node scripts/workflows.mjs show talk-motion
node scripts/workflows.mjs enable talk-motion
```

自己的原片、字幕、配音和导出放在你选择的工作目录。要把一句话从动画改成交视频模型演，保留原声、原句与起止时间，交给“补镜设计”重新定场面。故事短片暂开放[样片](../examples/gallery/README.md)。
