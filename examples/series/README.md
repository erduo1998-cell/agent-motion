# 同一份字幕，试几种委托

这五句是原创练习。从仓库根目录运行，只需 Python 标准库。以下命令均离线，不改工程、不提交生成。

## 从字幕直接跑一次

只做[口播动效](../../02-口播动效/README.md)，五句都留在本期制作。第二行只查第一句，`matches` 给候选，`route` 仍为 `make`。

```sh
python3 01-拆片建库/tools/template.py plan --srt examples/series/episode.srt --aspect 16:9
python3 01-拆片建库/tools/template.py plan --srt examples/series/episode.srt --aspect 16:9 --cue 1 --bundled
```

指定第一句的圆环版本，或明确让 Agent 在整份字幕里选模板、规划补镜，分别运行下面两行。

```sh
python3 01-拆片建库/tools/template.py plan --srt examples/series/episode.srt --aspect 16:9 --bundled --cue 1 --template pulse-card@1.1.0
python3 01-拆片建库/tools/template.py plan --srt examples/series/episode.srt --aspect 16:9 --bundled --use-templates --plan-inserts
```

最后一行的组合结果如下。删去 `--plan-inserts`，第四句也留在本期做。只想补这一镜可单用 `--cue 4 --plan-inserts`，不带库参数。

| 字幕 | 画面决定 |
| --- | --- |
| 1 · 请记住「下一站」。 | 圆环引出一个短标题。 |
| 2 · 同一条路线，步行更慢，骑车更快。 | 对照卡在同一屏保留两项和共同维度。 |
| 3 · 计时结果是 6 分钟。 | 数字卡在一起显示数值和单位。 |
| 4 · 举例说一张车票被风吹起。 | 给 AI 镜头规划。用票从起飞到落进水洼的动作演给观众看。 |
| 5 · 要显示那张路线图的来源和页码。 | 本期现做，把出处和页码按原文排在可编辑的图层中。 |

第四条只交生成规划，可以在 [补镜设计](../../03-AI镜头生成/README.md) 继续安排。这条交接只含规划线索，补镜设计还要按同版字幕填写场景、角色、机位和节拍。自己材料中说法没有这么直接时，Agent 要读相邻句和全文，然后用 [同一套查库条件](../../01-拆片建库/MATCHING.md) 补标后再跑。

## 换字并放回原声

下面用第 1 条的版本和时窗重渲。把 `work/host.mp4` 换成与 SRT 同版的口播底片。需要 Pillow、FFmpeg 和 ffprobe。路径确保指向你有权使用的底片和字体。

```sh
python3 01-拆片建库/tools/template.py instantiate pulse-card 1.1.0 --bundled --out work/next-stop --set 'title=下一站' --set duration=2.2
python3 01-拆片建库/tools/template.py render work/next-stop --font 'reference-library/typography/fonts/notosanssc/NotoSansSC[wght].ttf'
python3 examples/series/insert.py --host work/host.mp4 --srt examples/series/episode.srt --first 1 --last 1 --insert work/next-stop/preview.mp4 --output work/episode.mp4
```

按同样的命令对第 2、3 句分别用自己的实例目录、输出文件和实际版本。用无声模板画面覆盖选中时窗，再回到宿主画面，原音轨始终从宿主取。工作区里保留实例、换材值和渲染回执。只有字幕时可以先查看分配结果，拿到原声再核实词点。
