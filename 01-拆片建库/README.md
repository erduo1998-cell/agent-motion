# 拆片建库

存一个模板，下次就能省下重新做动画的时间。可新一期哪句话适合这个做法，光看模板还是得自己猜。建库时连同这句话跟画面为什么搭、动作在哪个词出现、多少字或几个对象能放下也存起来。这样口播 Agent 会自己查到合适的版本。下面两段出自同一个圆环工程。第二段换了标题、颜色和停留时间，圆点仍沿原来的轨道运动。

| 原版 · 2 秒 | 换材版 · 2.5 秒 |
| --- | --- |
| [![圆点沿轨道运动，标题出现又退场](../examples/gallery/orbit-original.gif)](examples/pulse-card/previews/original.mp4) | [![圆环换了标题和颜色](../examples/gallery/orbit-changed.gif)](examples/pulse-card/previews/replacement.mp4) |

作者在 YouTube 视频分析项目里也保存了自己的生产工程。可以从两期定稿对应的工程文件看实际做法：[《AI 带来的不只是提效》](../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../examples/originals/pdsa-cycle/README.md)。

## 用自己的片段试试

随包能试的三份原创练习工程都带搭配说明。[圆环标题](examples/pulse-card/manifest.json) · [并排对照](examples/split-compare/manifest.json) · [单个数字和单位](examples/number-card/manifest.json) · [作者定稿 PDSA 的原话和工程](../examples/originals/pdsa-cycle/README.md) · [用五句字幕自动选一遍](../examples/series/README.md)

给 Agent 一段有权使用的参考片，指出想留下的效果。它会对着原话看画面怎么进来、重点怎么出现，再存成能换内容的工程。下次只交新字幕，Agent 就能逐段查库。套得上的换成你的文字或图，接回原声。需要演一段具体动作的可以交 AI 镜头规划，不能套又要把数字、出处说准的就现做。

在仓库根目录运行下面的命令，然后用 Agent 打开本项目的新会话。

```sh
node scripts/workflows.mjs enable template-library
```

> 用这个圆环给下一期做片头，把标题换成我的片名，停留两秒半。先给我看预览。

## 工程怎么做

1. 看原话和画面怎样配合，记下触发动作的词、成立的原因和适用范围。[参考拆解](skills/am-study-reference/SKILL.md)
2. 重建动画，标出能改的地方，换一次内容检查效果。[制作模板](skills/am-build-template/SKILL.md)
3. 按新口播的意思查库，挑合适的版本换内容，对准那句话。[套用模板](skills/am-use-template/SKILL.md)
4. 需要声音时，给定稿的动作配上音效。[包装音效](skills/am-sound-template/SKILL.md)

做一批模板时，每人负责一个完整片段，另一人连看前后镜头和换材版。圆环样例用 Python 管理模板，用 Pillow 画图、FFmpeg 导出视频。[打开圆环工程](examples/pulse-card/) · [照着命令入库和换材](BACKENDS.md) · [Agent 分工说明](AGENTS.md)

![从挑一段、看原话、记搭法到存进库](../docs/flows/template-library.png)
