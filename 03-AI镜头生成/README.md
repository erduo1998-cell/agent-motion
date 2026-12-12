# AI 镜头生成

[作品展厅](../README.md) · [看同类样片](../examples/gallery/README.md#ai-镜头生成) · [工具与安装](../docs/getting-started.md)

字幕与指定时窗 → 镜头单、故事板或获准生成的视频。可只做本地方案。

打开仓库，把这句话发给 Agent，按需换成你的内容。

> 参考会议桌样片，只给我圈出的这句补一镜，用积木小人演出开口前的犹豫，先交四格故事板，不提交生成。

想把一句旁白演出来时，把字幕和你对画面的想法交给 Agent。它会先把人物和动作画成故事板，你可以只看画板。付费生图和视频生成分别需要授权，只有镜号、版本和预算获准后才提交视频。每个镜头都带着它对应的原句和时间，方便剪回口播。

| 积木小人想在会上提议 | 积木小人整理桌上的文件 |
| --- | --- |
| [![小人坐在会议桌边，犹豫着要不要开口](../examples/gallery/meeting.gif)](../examples/gallery/meeting-17.mp4) | [![小人和助手整理文件](../examples/gallery/model-work.gif)](../examples/gallery/model-work.mp4) |

[看两期共六个积木小人镜头](../examples/gallery/README.md#ai-镜头生成)

## 先试一个镜头

若要在岗位列表里点名调用，在仓库根目录运行下面的命令，再开新会话。

```sh
node scripts/workflows.mjs enable ai-shots
```

> 用纸桥样例里的字幕，挑出最需要演示的动作。先给我看四格故事板，我想确认手和纸的位置。

样例的旁白长 12 秒，只选中间 6 秒拍成镜头。你可以直接对照字幕和故事板，看这句旁白为什么需要四幅图。[打开字幕](examples/paper-bridge/voice.srt) · [看四格故事板](examples/paper-bridge/art/S01-board.png)

## 三步怎样接起来

1. 通读整份字幕，选出需要画面解释的几句，定场景、角色和动作。[补镜设计](skills/am-plan-inserts/SKILL.md)
2. 将同一镜头画成四格，你可以在这一步换人物的位置、改动作顺序。[绘制故事板](skills/am-board-inserts/SKILL.md)
3. 确认画面后，通过自己的服务账户提交，取回每个镜头的视频。[生成镜头](skills/am-generate-clips/SKILL.md)

这三步可以交给一位 Agent，也可以分镜号制作。总负责人保管整份字幕和已选故事板。随仓工具用 Python 在本地准备镜头，支持通过 ai778 接入 MiniMax H3。确认镜头和费用后再提交生成。[配置、试跑和取回视频](BACKENDS.md) · [Agent 分工说明](AGENTS.md)

![选择旁白、画故事板、确认画面，再生成镜头](../docs/flows/ai-shots.png)
