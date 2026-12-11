# 给五句原话选画面

这份练习的五句字幕是为项目自写的。把新的一段口播交给你的 Agent 时，它也会先问每句要让人看懂什么，然后查库。你可以看它选了哪一版、为什么合适，以及下一个段落打算自己做还是交给生成。

## 从字幕直接跑一次

从仓库根目录运行。查询只用 Python 标准库，无需预先安装流程或渲染工具。

```sh
python3 01-拆片建库/tools/template.py route --bundled --srt examples/series/episode.srt --aspect 16:9
```

| 字幕 | 画面决定 |
| --- | --- |
| 1 · 请记住「下一站」。 | 圆环引出一个短标题。 |
| 2 · 同一条路线，步行更慢，骑车更快。 | 对照卡在同一屏保留两项和共同维度。 |
| 3 · 计时结果是 6 分钟。 | 数字卡在一起显示数值和单位。 |
| 4 · 举例说一张车票被风吹起。 | 给 AI 镜头规划。用票从起飞到落进水洼的动作演给观众看。 |
| 5 · 要显示那张路线图的来源和页码。 | 本期现做，把出处和页码按原文排在可编辑的图层中。 |

第四条只交生成规划，可以在 [03 的镜头单](../../03-AI镜头生成/README.md) 继续安排。自己材料中说法没有这么直接时，Agent 要读相邻句和全文，然后用 [同一套查库条件](../../01-拆片建库/MATCHING.md) 补标后再跑。

## 换字并放回原声

下面用第 1 条的版本和时窗重渲。把 `work/host.mp4` 换成与 SRT 同版的口播底片。需要 Pillow、FFmpeg 和 ffprobe。路径确保指向你有权使用的底片和字体。

```sh
python3 01-拆片建库/tools/template.py instantiate pulse-card 1.1.0 --bundled --out work/next-stop --set 'title=下一站' --set duration=2.2
python3 01-拆片建库/tools/template.py render work/next-stop --font 'reference-library/typography/fonts/notosanssc/NotoSansSC[wght].ttf'
python3 examples/series/insert.py --host work/host.mp4 --srt examples/series/episode.srt --first 1 --last 1 --insert work/next-stop/preview.mp4 --output work/episode.mp4
```

按同样的命令对第 2、3 句分别用自己的实例目录、输出文件和实际版本。用无声模板画面覆盖选中时窗，再回到宿主画面，原音轨始终从宿主取。工作区里保留实例、换材值和渲染回执。只有字幕时可以先查看分配结果，拿到原声再核实词点。
