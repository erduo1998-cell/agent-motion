# 把画面做出来

画面需要文字、线条或图解时，可以直接用浏览器的画布。需要相机绕过物体、物体彼此遮挡时，可以沿用仓内的 Three.js 工具。两种做法都按原声时间画每一帧。把同一秒画两遍，文字和人物应落在同一位置，这样才方便改一句、重算那几秒。

## 从真实案例开始

- [《AI 带来的不只是提效》](../examples/originals/ai-beyond-efficiency/README.md)保留前 12.9 秒的快切成片。从眼中的红字飞出起，可以修改题字、人物粒子和文字缩小的动作，也可以整段换掉前面的快切。
- [《PDSA 循环》](../examples/originals/pdsa-cycle/README.md)可以修改完整镜头的字母卡、运镜和合环动作，再配上当期音效。

两个工程都附有在 Apple Silicon Mac 上重新出片的命令。

<a id="先用字幕查库"></a>

## 可选的字幕规划

独立制作可以直接用原声安排画面。批量读字幕时可试[五句练习](../examples/series/README.md)。`plan` 默认只做口播，带库参数也只给参考。创作者选了复用，才用 `--template` 或 `--use-templates` 选版本并建本期实例。仅在选定时窗用 `--plan-inserts` 规划补镜。合成以原声为准。

## 准备口播工具

做真人口播合成，可以在仓库根目录用下面的命令准备浏览器、视频工具和人物抠像环境。第二行检查当前环境能否处理人物层。

```sh
npm run onboard:talk
npm run doctor -- --matting
```

原视频、原声、人物蒙版和同帧彩色层使用同一个时间起点。导出前检查图解出场的那句话，以及从图解切回真人时人物和声音是否接得上。[安装说明](../docs/getting-started.md)

## 把整个网页场景或某一句导成 MP4

在仓库根目录运行。下面两条可直接用随仓的 1 秒转方块测试页试跑。第一条导出整段，第二条只重画字幕第 2 句。输出文件使用新名字。

```sh
node 02-口播动效/tools/render.mjs tests/fixtures/smoke.html work/full.mp4
node 02-口播动效/tools/render.mjs tests/fixtures/smoke.html work/cue-2.mp4 --srt tests/fixtures/render-window.srt --cue 2
```

换成自己的片子时，把第一个路径换成仓库内的场景网页，把字幕换成与原声同版的 SRT。`--cue` 后面填字幕里那句前面的数字。上例按网页的 12 fps 出片，整段 12 帧。第 2 句从 0.207 秒到 0.360 秒，取原片第 3、4 帧（从 0 起）。MP4 从头播放，画面从原片对应时刻接上。只画这两帧。这里导出的是画面，配音和音效留到合成时按原时间放回。

网页用 `window.film.duration` 给出时长（秒），用 `fps` 给出帧率，用 `renderAt(seconds)` 画出原片任意一秒。需要等字体或素材时，用 `ready` 或让 `renderAt` 返回 Promise。旧网页省略 `fps` 时沿用 24 fps。要改变输出帧率，在命令末尾加 `--fps 25` 或 `--fps 30000/1001`。帧率须为有限正数。整片的帧数沿用「时长 × 帧率，四舍五入」的规则，结果为 0 帧时会提示。字幕取开始时刻及以后、结束时刻之前的帧，并在整片的最后一帧截止。

旧命令 `node workflows/talk-motion/tools/render.mjs` 接受相同参数。支持换版的网页可在 MP4 路径后指定 `original` 或 `replacement`，调用网页的 `setVariant` 切换内容。上面的转方块页用于核对工具。作者两段定稿的重出方法见本页上方各自工程的说明。
