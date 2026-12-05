# 用同一个包装做下一期

这段字幕是为练习新写的。一条四秒的小片中，第二句话从 1 秒到 3 秒。练习把做好的包装放在这两秒，前后回到原画面，声音接着走。真实栏目用自己的剪辑底片和原声替换底片即可。

从仓库根目录运行，下面的文件都放在自己的工作目录中。需要 Python、Pillow、FFmpeg 和 ffprobe。若系统使用 `python` 或 `py -3`，替换命令里的 `python3`。

```sh
mkdir -p work
python3 workflows/template-library/tools/template.py add workflows/template-library/examples/pulse-card --library work/library
python3 workflows/template-library/tools/template.py list --library work/library
python3 workflows/template-library/tools/template.py instantiate pulse-card 1.0.0 --library work/library --out work/title --set 'title=NEXT STOP' --set 'accent=#72CCA6' --set duration=2
python3 workflows/template-library/tools/template.py render work/title
```

上一步得到本期改过字的两秒镜段。下面生成一条带声音的练习底片，再把新包装放回第二句话。

```sh
ffmpeg -f lavfi -i color=c=navy:s=640x360:r=24:d=4 -f lavfi -i sine=frequency=220:duration=4 -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest work/host.mp4
python3 examples/series/insert.py --host work/host.mp4 --srt examples/series/episode.srt --first 2 --last 2 --insert work/title/preview.mp4 --output work/episode.mp4
```

交接材料是同版字幕、宿主底片、模板版本、本期镜号和渲好的镜段。这个示例沿用底片的声音，只替换第二句话的画面。需要场内遮挡或相机穿过模板时，由场景和摄影岗位接收分层素材，在原场景工程里完成。

## 放回口播片里

同一份模板可以直接放进口播动效的“纸张交接”镜头。用上面做出来的包装替换第 1 到 3 秒，其他时间仍播放原画面。练习字幕给出插入窗口，该工程的演示底片为静音。[看放回去的效果](combined.mp4) · [看原版](../creator/ai-efficiency/preview.mp4)

```sh
python3 examples/series/insert.py --host examples/creator/ai-efficiency/preview.mp4 --srt examples/series/episode.srt --first 2 --last 2 --insert work/title/preview.mp4 --output work/with-talk.mp4
```
