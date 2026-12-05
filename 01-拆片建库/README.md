# 拆片建库

把一段喜欢的片头、标题或转场存成模板。下面两段出自同一个圆环工程。第二段换了标题、颜色和停留时间，圆点仍沿原来的轨道运动。

| 原版 · 2 秒 | 换材版 · 2.5 秒 |
| --- | --- |
| [![圆点沿轨道运动，标题出现又退场](../examples/gallery/orbit-original.gif)](examples/pulse-card/previews/original.mp4) | [![圆环换了标题和颜色](../examples/gallery/orbit-changed.gif)](examples/pulse-card/previews/replacement.mp4) |

作者在 YouTube 视频分析项目里也保存了自己的生产工程。可以从两期定稿对应的工程文件看实际做法：[《AI 带来的不只是提效》](../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../examples/originals/pdsa-cycle/README.md)。

## 用自己的片段试试

给 Agent 一段有权使用的参考片，指出想留下的效果。它会把入场、停留和退场做成可编辑工程，连同原版和换材预览一起存进你的库。下次给它新字幕和模板名，它会在本期工程里换内容，再把镜头交给剪辑。

在仓库根目录运行下面的命令，然后用 Agent 打开本项目的新会话。

```sh
node scripts/workflows.mjs enable template-library
```

> 用这个圆环给下一期做片头，把标题换成我的片名，停留两秒半。先给我看预览。

## 工程怎么做

1. 找出参考片中效果从哪一帧开始、在哪一帧结束。[参考拆解](skills/am-study-reference/SKILL.md)
2. 重建动画，标出能改的地方，换一次内容检查效果。[制作模板](skills/am-build-template/SKILL.md)
3. 按本期字幕选模板、换内容、对准那句话。[套用模板](skills/am-use-template/SKILL.md)
4. 需要声音时，给定稿的动作配上音效。[包装音效](skills/am-sound-template/SKILL.md)

做一批模板时，每人负责一个完整片段，另一人连看前后镜头和换材版。圆环样例用 Python 管理模板，用 Pillow 画图、FFmpeg 导出视频。[打开圆环工程](examples/pulse-card/) · [照着命令入库和换材](BACKENDS.md) · [Agent 分工说明](AGENTS.md)

![从选一段参考片、拆开动作到把模板存进库](../docs/flows/template-library.png)
