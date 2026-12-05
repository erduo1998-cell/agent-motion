# 把画好的故事板变成小镜头

本包带一个 MiniMax-H3 的 ai778 / DMC 接口。制作顺序是定口播时窗、画故事板、编译其中的干净参考图、生成、收回单段视频。只有“提交”会创建收费任务。可以一直做到编译再停下。Python 3.9+ 能运行公开适配器，下载验片另需 ffprobe。

## 从纸桥开始

从本流程目录运行。把工作目录换成你自己的私有目录。它保存请求原文、输入参考图和任务账本，后续命令沿用同一目录。

```sh
python3 tools/clips.py compile examples/paper-bridge/storyboard.json --work ./my-clips
python3 tools/clips.py receipt S01 --work ./my-clips
```

这段示范把整篇 4–10 秒的字幕时窗做成一个 6 秒镜头，四张参考图按序送给模型。屏幕会显示 `fingerprint`。它绑定整份冻结故事板（含方案、字幕和源图的摘要）、镜号、原时间窗、原句编号和实际模型请求。想改镜头时先修改故事板，审过后在新版本的工作目录编译；先前的未知任务仍须按原账本核清。

## 接自己的服务账户

把你自己的 ai778 key 放入当前进程的 `AGENT_MOTION_H3_KEY` 环境变量。请在本机设置，使用该账户独占的 MiniMax-H3 / DMC-default 线路。编译和查看本地记录不需要它。下列命令里的 `FINGERPRINT`、`MAX_COST`、`PROVIDER_TASK_ID` 均用本次的实际值替换。

```sh
python3 tools/clips.py quote S01 --work ./my-clips
python3 tools/clips.py submit S01 --work ./my-clips --approve FINGERPRINT --max-cost MAX_COST
python3 tools/clips.py status S01 --work ./my-clips
python3 tools/clips.py fetch S01 --work ./my-clips
```

核价读取当前线路的 768P 秒价、免费参考图数和超出后的单图价。`MAX_COST` 和核价使用同一平台计价单位。只有创作者批准具体镜头和预算后执行提交。每次命令只处理一镜，批量时至多保持两镜同时在途。生成时间按整秒向上取到 4–15 秒，剪回时使用原字幕时窗。声音采用原场景动作声提示，实际结果要试听。仅提交动作描述、3–5 张授权参考图、画幅、时长与 768P 分辨率。服务地址为 `https://api.lk888.ai`，提交使用 `POST /v2/video_generation`，取回使用 `GET /v2/query/video_generation/{id}`。

提交前会先锁定这笔任务；即使掉线，同一账本也不会重发。若显示 `submission_unknown` 且没有原任务号，在平台账户核对这笔请求。取得对应的真实任务编号后，把它绑定到同一镜头，再运行 status、fetch。

```sh
python3 tools/clips.py recover S01 --work ./my-clips --approve FINGERPRINT --task-id PROVIDER_TASK_ID
```

下载到 `my-clips/S01.mp4`，只从服务返回的 HTTPS 媒体链接取流。工具用 ffprobe 读取实际视频帧数、尺寸和时长，同时报告是否含音轨、实际画面能否覆盖时窗，并留存文件 SHA-256；下载失败可再次 fetch。已有文件会对照账本复查。用 `python3 tools/clips.py charges S01 --work ./my-clips` 查看平台是否已结算以及最终扣款。核清原声、角色和动作后再交付；需要 4K 时先由创作者审片，再用本机有权使用的超分工具放大并另存，保留 768P 原段。公开适配器交付的是模型返回的原段。换供应商时另验帧锚点数量、时长、价格与原任务恢复，不在运行中自动切换。
