# Agent Motion · Make a video with your agent

Open this whole folder in your coding agent. Tell it what you have, what the viewer should see, and where you want to stop. You can start with a single shot.

Start a story in Claude Code, WorkBuddy, Cursor, Gemini CLI, Codex or AGY. Follow the host guide to identify the director, author and reviewer in separate chats. [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

An editable template saves animation work. Choosing the right picture for each line is a separate job. When you save a design, also record what the speaker was saying, how the picture helped, and when it works. The talking-head workflow checks that library for each new line. It adapts a fit, hands a scene or action to AI shot planning, or builds a custom visual for things like exact figures and quotations. [Try the five-line example](../../examples/series/README.md).

## Choose a job

- **[Save an effect](../../01-拆片建库/README.md)** — Study one complete entrance and exit, rebuild it as a template, then test it with different words.
- **[Animate an explanation](../../02-口播动效/README.md)** — Keep the speaker’s audio and put the drawing or title on the word that needs it.
- **[Generate a cutaway](../../03-AI镜头生成/README.md)** — Plan who does what, look at the storyboard, then ask the video model to perform it.
- **[Make a story film](../../04-故事短片/README.md)** — Start with a question. Approve the narration and a still from each scene, then follow the crew through animation and filming in Blender.

**Before a full production**　In the author’s AGY tests, one full run took about 10–12 hours and used roughly 50% of the Gemini Ultra 5x weekly quota. Length and revisions affect usage. You can start with just the topic or script.


## Examples

| Reusable title | Talking head · before and after |
| --- | --- |
| [<img width="250" src="../../examples/gallery/orbit-original.gif" alt="Reusable title">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img width="250" src="../../examples/gallery/greening-compare.gif" alt="Talking head · before and after">](../../examples/gallery/greening-compare.mp4) |
| **Generated cutaway** | **Story film · Potala Palace** |
| [<img width="250" src="../../examples/gallery/meeting.gif" alt="Generated cutaway">](../../examples/gallery/meeting-17.mp4) | [<img width="145" src="../../examples/gallery/potala.gif" alt="Story film · Potala Palace">](../../examples/gallery/potala.mp4) |

**Production archive · final footage and project files** · [《AI 带来的不只是提效》](../../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../../examples/originals/pdsa-cycle/README.md) · [All examples](../../examples/gallery/README.md)

## Installation and quick start

Install Node.js 22 or newer. Clone the repository and list the available workflows.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

See the story-film roles and enable them in this project.

```sh
node scripts/workflows.mjs show story-film
node scripts/workflows.mjs enable story-film
```

On Windows and Linux, open this repository in your own coding agent. Have it set up the tools for your chosen workflow, fix any local installation errors and run a bundled example.

To add the talking-head skills to your project, run the first command. The second installs the tools for real footage, including person matting. You can also double-click `start.command` on macOS or `start.bat` on Windows.

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

For the JavaScript dependencies alone, run `npm ci`. To browse the examples, start the local server and open `http://127.0.0.1:8793/examples/gallery/`.

```sh
npm run serve
```

[中文首页 · 4 diagrams](../../README.md) · [21 skills](../skills.md) · [License](../../LICENSE)

Commercial use requires separate written permission.

## Paperstage

Paperstage turns an existing voice track and matching SRT into an editable, single-take papercraft animation. It accepts native image tools, browser downloads and images supplied by the user. [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

Select a preview to download the full video with sound.

| The Jensen Huang Story · 48 s | Bitcoin and AI Cryptography Risks · 46.67 s | The Eisman Podcast · 16 s |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="280" alt="Paper folds open on the Jensen Huang story">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="280" alt="The camera travels through a papercraft Bitcoin scene">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="280" alt="A credit file and podcast elements unfold">](../../05-纸艺长镜头/examples/podcast.mp4) |

`node scripts/workflows.mjs enable paperstage`
