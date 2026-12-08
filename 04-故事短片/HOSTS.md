# 用自己的编程 Agent 拍故事短片

导演、制作和独审可以在同一个项目文件夹里工作。每个人要有自己的会话，制作人改工程，独审者打开交件给结论。先在创作者授权访问的本地文件夹试跑。

**Windows 用户请让本机的编程 Agent 完成适配。** 正式派工需要 Linux 文件锁。请在同一套 WSL 里打开仓库、启动各岗位的编程 Agent，并准备 Python、Blender 和 FFmpeg。工程放在 WSL 的 Linux 文件系统中。这样，运行派工命令的工具能直接收到对应会话号。只在 Windows 对话里调用 `wsl.exe` 运行 Python，可能会丢失会话号。Linux 用户由本机编程 Agent 在工程目录检查依赖，再按下面的方法检测。

## 复制给导演

> 请打开 Agent Motion 仓库，读 `04-故事短片/AGENTS.md`。我想讲【填选题】。先告诉我开整集大约需要的时间和额度，再出选题简报。请在你自己的命令工具里检测会话号，给作者和独审各开一个独立任务，让他们分别检测并回传自己的岗位编号。把本场要改的拍、字幕和接点交给作者。独审退回时，先判断原作者是否适合续修；通过后再进入下一环。

让**每个会话里的 Agent**从仓库根目录运行一次。只读取当前命令工具收到的宿主信息，不读取聊天记录或密钥。

```sh
python3 04-故事短片/tools/blender-capability/story_host.py whoami
```

成功会显示 `host`、`actor` 和 `posix`。让作者把自己的 `actor` 发给导演，导演在派工命令的 `--actor` 处填这个值。岗位在自己的会话执行 `run`；独审者用自己的编号执行签审。恢复对话时在原软件的历史任务里找原对话。`actor` 是工作单上的编号。具体的 `start`、`packet`、`review` 和 `decide` 命令见[派工手册](tools/blender-capability/production-handoff.md)。

## 在哪儿开工

| 工具 | 导演和作者怎样开始 | 同岗位返修、独审怎样安排 |
| --- | --- | --- |
| **Claude Code** | 在仓库根目录运行 `claude`，把上面的开工指令发给它。让作者和独审在同一目录各自启动一个新的 Claude Code 会话，分别运行 `whoami`。 | 原岗位获准续修时用 `claude --resume` 选择原对话，核对岗位号。每轮独审新开会话。普通 Claude 网页聊天如没有本地命令工具，可先写方案。[官方会话说明](https://code.claude.com/docs/en/how-claude-code-works) |
| **腾讯 WorkBuddy** | 选本仓库作工作目录，在桌面分别“新建任务”。让每个任务用自己的命令工具检测，输出应是 `workbuddy`。桌面未传会话号时，在仓库目录打开两个终端，各自运行 `codebuddy`。找不到命令可按[官方安装指南](https://www.workbuddy.cn/docs/cli/installation)安装，再用 `codebuddy --version` 检查。 | 从历史任务打开获准续修的原任务。CLI 可用 `/resume`。每轮独审另建任务。如果两个任务检测到相同编号，把它们改为两个独立会话再派工。[桌面任务说明](https://cloud.tencent.com/document/product/1831/134391) · [CLI 会话命令](https://www.workbuddy.cn/docs/cli/slash-commands) |
| **Cursor** | 用 Cursor 打开仓库，在 Agent 模式下新建聊天，让 Agent 用 Shell 工具运行检测。检测识别该工具传入的 `CURSOR_CONVERSATION_ID`。 | 续修回到原聊天；独审新开聊天。版本或工具不传会话号时，可以做未签审材料，交给能识别身份的会话正式接件。[Cursor 多 Agent 说明](https://cursor.com/changelog/2-4) |
| **Gemini CLI** | 适用于已用 Gemini API、Vertex AI 或仍有效的组织许可接通 `gemini` 的用户。在同一目录分别启动，按下节接通命令工具。使用个人免费版或 Google AI Pro／Ultra 订阅登录的用户请选下一行的 Antigravity。[Google 个人版迁移说明](https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals) | 导演批准续修时用 `/resume` 找回原会话。独审另起一个新的 Gemini CLI 会话。[官方命令](https://geminicli.com/docs/reference/commands/) |
| **Codex、Antigravity（AGY）** | 各自打开本项目，派出独立任务后分别检测。原版已有的任务编号和工作单继续有效。 | 原岗位续修使用派工器给出的返修轮次；跨工种和每轮独审使用新会话。 |

如果当前产品能读文件，却不能运行命令或区分会话，可以先写稿、画分镜、整理素材，把文件交给有独立会话的岗位。遇到检测失败，先检查是否在 Agent 自己的命令工具里运行、是否从其他 Agent 内嵌启动，以及宿主版本。不手填会话变量，也不让导演代签。各宿主自行决定是否计费，作者的历史额度实测只对应其 AGY 环境。

## 给 Gemini CLI 接通 Shell

Gemini 的工具钩子会收到当前会话号。要在 macOS、Linux 或 WSL 上跑正式派工，将下面的配置合入本仓库 `.gemini/settings.json`，保留已有的 `context` 和其他钩子。在信任这个项目的 Gemini CLI 新会话中启用它，再用上面的命令检测。

```json
{
  "hooks": {
    "BeforeTool": [{
      "matcher": "^run_shell_command$",
      "hooks": [{
        "name": "agent-motion-story-session",
        "type": "command",
        "command": "python3 \"$GEMINI_PROJECT_DIR/04-故事短片/tools/blender-capability/story_host.py\" gemini-hook"
      }]
    }]
  }
}
```

钩子仅为提到 `story_host.py` 或 `stage_handoff.py` 的命令传递本次事件的会话号。正式制作工具由派工器的 `run` 启动，继承同一个身份。若子 Agent 共用同一会话号，就改用单独的顶层会话。[Gemini 钩子事件与返回格式](https://geminicli.com/docs/hooks/reference/)

## 检查独立分工是否成立

开两个会话运行检测，应得到不同的岗位号；回到第一个会话再运行，应得到第一次的岗位号。正式派工还会核对执行者、导演、独审和轮次。要换工种就开新会话；本环独审退回，或下游独审退回实际使用的上游版本时，先核上游签审、原岗位范围和会话上下文。适合续修就恢复原会话领新单，需要换人就建新会话领同一条退件意见。各宿主使用同一套[退回命令](tools/blender-capability/production-handoff.md#退回哪一步)。

### 这些入口验证到了哪一步

- **Claude Code 2.1.316** 在 macOS 上用真实的会话启动钩子运行了四次检测。两个新会话得到不同岗位号，指定同一会话号的两次检测返回同一岗位号。
- **WorkBuddy 5.3.14** 核对了桌面随附的 Code CLI 2.115.0。用该版本给 Bash 传递会话号的原函数启动检测，确认换会话会换号，沿用会话会保持原号。桌面登录后的“新建任务”尚待实机复核。
- **Gemini CLI** 用官方规定的事件格式，从本页配置直接运行了钩子。身份检测和派工帮助命令均成功，普通命令照常执行。此次验证在本地模拟了 Gemini 发送的事件。上述检查均未调用付费模型。
