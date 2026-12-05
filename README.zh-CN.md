# Agent Motion

**你来决定观众该看见什么，Agent 帮你把它做出来。** 这里说的 Agent，就是能打开你的文件、照着你的话做事的 AI 助手。有人只有一句话想配个镜头，有人想做一整集故事，也有人只想把今天做好的动画留到下周再用。这版可以用前三条路。第四条“故事短片”先放两部作品给你看，制作入口等新版准备好再开放。

| 你想做什么 | 试哪一个 | 最后拿到什么 |
|---|---|---|
| “这个效果真好，下次我想换成自己的字。” | [拆片建库](#拆片建库) | 能换字、换图、再做一次的模板 |
| “我讲到这里时，让这张图跟着动。” | [口播动效](#口播动效) | 跟声音对得上的动画，还有能接着改的工程 |
| “我说到开会，你帮我拍几个小人开会的镜头。” | [AI 镜头生成](#ai-镜头生成) | 一段段能剪进视频的小镜头 |
| “我想讲一封信怎样坐上地下火车。” | [故事短片](#故事短片) | 先看两部作品，制作入口准备中 |

[English](README.en.md) · [Español](README.es.md) · [Français](README.fr.md) · [日本語](README.ja.md)

## 第一次用

1. 下载并解压这个仓库，用你的 Agent 打开整个文件夹。可以先看样片，或者直接打开下面的两个可编辑例子试着换字。
2. 把这次要用的材料告诉它。比如把口播和字幕放在一个文件夹，说 **“讲到‘交给下一位’时，让两张纸从左边递到右边。先给我看这一段。”**
3. 看它交回来的东西，告诉它哪里要改。你可以说“再慢半拍”“留住人物的脸”“我只要故事板”。要装什么，由你选的那条路决定。[安装与工具](docs/getting-started.md)

## 拆片建库

有时你喜欢的只是片里三秒钟。把整段的开头、中间和结尾找出来，就知道一行字是怎样进来、停住、走掉的。做完再换一套内容试播，才能知道这个效果下次还用不用得上。

![拆片建库。选一段，拆开看，做模板，换内容试播，存起来，下次再用。](docs/flows/template-library.png)

**你可以说** “把我这段圆环标题做成模板，下一期我要换标题和颜色。” 打开两段看，圆点绕过同一圈，字、颜色和停留时间已经换了。参考片和拆片笔记放在你自己的电脑上。[看原版](workflows/template-library/examples/pulse-card/previews/original.mp4) · [看换内容后](workflows/template-library/examples/pulse-card/previews/replacement.mp4) · [怎样保存、修改和再用这个模板](workflows/template-library/BACKENDS.md)

## 口播动效

你讲“交给审稿人”，画面里的纸就该在这句话落下时递过去。先听人怎么说，再决定哪句话留着真人、哪句话让画面来讲。以后只改一句，也能找到对应的字和动作。

![口播动效。给出口播，选要解释的话，准备图和字，跟着声音动，切回真人，交出视频和工程。](docs/flows/talk-motion.png)

**你可以说** “保留我的原声。讲到哪层文件出错，就把哪层抽屉拉出来。” 下面两套都是从创作者自己的节目里取一段，重新整理成可公开改字的工程。下载后双击各自的 `index.html`，点“换材”就能看到另一版。

| 《AI 提效》里的纸张交接 | 《通用智能体项目制·实操》里的四层抽屉 |
|---|---|
| 纸张一叠叠送去审稿，箭头告诉你工作交到了谁手里。[看视频](examples/creator/ai-efficiency/preview.mp4) · [看换字后](examples/creator/ai-efficiency/replacement.mp4) · [打开工程说明](examples/creator/ai-efficiency/README.md) | 讲哪一层就拉出哪一层，其他抽屉还待在原处。[看视频](examples/creator/project-practice/preview.mp4) · [看换字后](examples/creator/project-practice/replacement.mp4) · [打开工程说明](examples/creator/project-practice/README.md) |

## AI 镜头生成

有些话适合演出来。比如“他本来想举手，又把手放下了”。先决定是谁、坐在哪里、手怎么动，再把动作画成几张故事板。你可以在花时间生成视频前，就指出“这个人坐错边了”。

![AI 镜头生成。圈几句话，定角色和动作，画故事板，挑画面，让图动起来，交回小镜头。](docs/flows/ai-shots.png)

**你可以说** “这一句用积木小人来演。一个人想提方案，又有点犹豫。先给我看故事板。” 点下面的小图看一条，再进放映室看同一期的其他镜头。

| 十月 · 会议桌上的提案 | 十一月 · 模型焦虑与获利者 |
|---|---|
| [![一位积木小人坐在会议桌前](examples/gallery/meeting.gif)](examples/gallery/meeting-17.mp4) | [![积木小人整理桌上的文件](examples/gallery/model-work.gif)](examples/gallery/model-work.mp4) |

[看两期共六条积木小人镜头](examples/gallery/README.md)

## 故事短片

**先看样片。** 一封信上一秒还在桌上，下一秒已经上了邮车。这个过程看不看得懂，取决于人物怎么拿、布景怎么摆、镜头有没有拍到。下面这张图讲的是一部短片要做的几件事。新版工作方式正在整理，作者确认后再开放制作入口。

![故事短片。写旁白、录声音、排故事，分工搭景和做角色，排动作、拍镜头，再合成审看。](docs/flows/story-film.png)

**看样片时试试找一件事** 在折纸邮局里，信是怎样从人手里送到小车上的？

| 《应县木塔》 · Gemini 新样片，全片 2 分 45 秒 | 《伦敦邮政铁路》 · 折纸布景，有声节选 17 秒 |
|---|---|
| [![一起走进应县木塔](examples/gallery/pagoda.gif)](examples/gallery/pagoda.mp4) | [![信件走进折纸邮局](examples/gallery/mail-rail.gif)](examples/gallery/mail-rail.mp4) |

## 下周再做一期，会发生什么？

这周先说“把这段标题存起来”。下周把新字幕和新地名交给 Agent，说“第二句话用上周的模板”。它从库里取出你选好的那版，换地名，把新镜段放回那句话的位置。剩下的画面继续照原来的计划做。你可以只用一条路，也能让两条路在一个镜头上接起来。[试一次两秒钟的交接](examples/series/README.md)

**怎样分工取决于作品。** 一段文字动画可以由一个 Agent 从头改到尾。做一批模板可以每人做一段，再由另一人验换字后的效果。AI 生镜头会分三步，三步可以由同一个 Agent 顺着做。作品讲什么、保留哪一版、听起来合不合适，决定权都在创作者。

[全部样片和播放链接](examples/gallery/README.md) · [下载后双击打开的放映室](examples/gallery/index.html) · [查看当前可用的 11 项本领](docs/skills.md) · [参与维护](CONTRIBUTING.md) · [项目许可](LICENSE)

项目自有代码、文档和指定模板按现行非商业许可开放，商用需另行取得授权。放映室的影片供观看，字体等第三方材料按各自的许可使用。[商用说明](COMMERCIAL-LICENSE.md) · [其他材料说明](THIRD_PARTY_NOTICES.md)
