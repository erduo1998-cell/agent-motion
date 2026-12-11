# 包装模板的渲染与入库

从本流程目录执行下列命令。模板工程、模板库和每期实例分别存放。库中每个 ID 和版本只登记一次，每期实例使用新的输出目录。命令只收取清单点名的工程文件和预览。

## 跑一遍原创样例

安装 Python 3.9+、Pillow 10.1+、FFmpeg（支持 libx264）和 ffprobe。基础入库、枚举和实例化只需要 Python。随包的 Pulse Card 工程用可编辑的圆轨、标点和标题做一个带入场与退场的包装，两段预览同属这个工程。[原版](examples/pulse-card/previews/original.mp4) · [换材版](examples/pulse-card/previews/replacement.mp4)

```sh
python3 tools/template.py add examples/pulse-card --library ./my-library
python3 tools/template.py list --library ./my-library
python3 tools/template.py instantiate pulse-card 1.1.0 --library ./my-library --out ./my-episode --set 'title=BLUE HOUR' --set 'accent=#71D7DF' --set duration=2.5
python3 tools/template.py render ./my-episode
```

实例的 `source/layout.json` 控制画幅、帧率、轨道位置、字的位置、进退场节奏，`instance.json` 保存本期替换。修改后再渲染，得到 `preview.mp4` 和 `render.json`。后者登记实际帧数、帧率、持续时间、是否有声、输出摘要与源文件摘要。实例在排版时自动适配标题宽度，中文或其他字形可用本机有权使用的相应字体通过 `render ./my-episode --font FONT_FILE` 指定。原版为 640×360、24 fps、48 帧；换材版为 60 帧，两者均是纯画面。按原声或整片最终格式渲染时，在实例中改画幅、帧率和时长。

几何模板的渲染记录也列出 Pillow 版本。传入自己的字体时，记录会保存字体文件的 SHA-256 供下次重渲核对；字体文件与本机路径留在使用者自己的电脑里。

## 登记已有的可编辑工程

复制 [样例清单](examples/pulse-card/manifest.json) 的结构。为每种设计取一个 `id`，用三段数字标注版本。清单列出以下内容。

- `backend` 可以用内置圆环 `pulse-card`、对照 `split-compare`、数字 `number-card` 或现有外部工程 `external`。新增工程须提供 [`match` 话画搭配记录](MATCHING.md)。
- `files` 逐个列出 `source/` 内的工程入口、资产及其授权记录。登记由用户确认可使用的文件，排除凭证、机器配置、原参考片和缺乏转授权的分析材料。目录遍历、隐藏文件及符号链接会被拒绝。
- `slots` 是允许本期替换的参数名，`defaults` 给出基线值。外部工程的作者在工程适配层把这些参数接回自己的内容配置。几何模板支持 `title`、`accent` 和秒数 `duration`。
- `previews.original` 和 `previews.replacement` 是同一版本完整出片的两个相对路径，放在 `previews/`。已验收的案例连同经过权利核对的两条预览一起登记。未够公开条件的片段可在创作者自己的本地库使用。`description` 可记录适用场合。库内保留输入的文件名和布局。
- 工程作者把可复核的入场、主动作和退场帧，能换的文字或素材及限制写在工程内随行说明里，并在 `files` 中列名。检查替换版的遮挡、字宽、焦点及退场衔接后，再登记通过版本。

## 接入自有 Rust / fframes / SkSL 工程

可把工程自己的源代码、Cargo.lock、分层素材及参数文件都列进 `source/`，使用 `backend: external`。在本期实例应用替换参数，保持逐帧求值、独立图层和既有渲染入口。采用双遍工程时，第一遍生成可独立取样的图层，第二遍处理机位、焦点和合成。提交前验证换材后的真实输出与按绝对帧得出的关键帧。

对使用 Cargo 的工程，由操作者先检查依赖、构建脚本、字体和素材，再从实例手动运行受信任的入口。例如用 `cargo build --locked --release --manifest-path ./my-episode/source/Cargo.toml` 构建自己选用的工程，按该工程的参数约定渲染出视频。不同 Rust 工程各自提供渲染参数，上游架构可查 [ff-tracking 指定版本](https://github.com/mrsarac/ff-tracking/tree/579f5be9e10023164bc2fe7e5b955dea20ddd1c9)。公共模板工具只接收已渲染的输出，保留可编辑源在实例内。

```sh
python3 tools/template.py render ./my-episode --video ./my-episode/native-output.mp4
```

外部后端收件会将视频及可选音频重新封装为 MP4，统计实际解码帧数，写入与内置后端同结构的交付记录。把镜号、原句、实声起止、使用版本及回切点记入本期包装表，连同实例与可裁切镜段交给剪辑。包内的离线样例覆盖几何后端及外部成片收件；外部引擎的构建、绘制效果和许可随选定工程分别核验。
