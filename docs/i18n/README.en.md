# Agent Motion · Make a video with your agent

Open this whole folder in your coding agent. Tell it what you have, what the viewer should see, and where you want to stop. You can start with a single shot.

Choose any of five independent workflows. You decide the look, the time range and which workflows to combine. Your agent designs, builds, checks and revises within that scope. Looking up a template only returns ideas. Switching styles, adding workflows and incurring extra charges require your approval.

## Choose a job

[Animate a talking head](../../02-口播动效/README.md) · [Save a title as a template](../../01-拆片建库/README.md) · [Cutaway](../../03-AI镜头生成/README.md) · [Story film](../../04-故事短片/README.md) · [Papercraft in one take](../../05-纸艺长镜头/README.md)

## Examples

### [Animate a talking head](../../02-口播动效/README.md)

[<img src="../../examples/gallery/greening-compare.gif" width="345" alt="Before and after · muted">](../../examples/gallery/greening-compare.mp4)

[Start here →](../../02-口播动效/README.md) · `node scripts/workflows.mjs enable talk-motion`

Bring your footage and matching SRT. Get an editable segment with the original audio. Local graphics need no template or paid generation.

> Like the garden comparison, cut from me to a 3D model of the layout I describe, reveal each area on cue, then cut back to me. Keep my audio.

- AI 带来的不只是提效 · [Watch](../../examples/originals/ai-beyond-efficiency/preview.mp4) · [Project](../../examples/originals/ai-beyond-efficiency/README.md)
- PDSA 循环 · [Watch](../../examples/originals/pdsa-cycle/preview.mp4) · [Project](../../examples/originals/pdsa-cycle/README.md)

### [Save a title as a template](../../01-拆片建库/README.md)

[<img src="../../examples/gallery/orbit-original.gif" width="280" alt="Original → new title">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) [<img src="../../examples/gallery/orbit-changed.gif" width="280" alt="Original → new title">](../../01-拆片建库/examples/pulse-card/previews/replacement.mp4)

[Start here →](../../01-拆片建库/README.md) · `node scripts/workflows.mjs enable template-library`

Bring a clip you can use and the spoken line. Get an editable template and two local previews.

> Save this orbit title as a template. Keep the entrance and exit, change the title and color, and show both versions.

[Try five lines](../../examples/series/README.md)

### [Cutaway](../../03-AI镜头生成/README.md)

[<img src="../../examples/gallery/meeting.gif" width="300" alt="Cutaway">](../../examples/gallery/meeting-17.mp4)

[Start here →](../../03-AI镜头生成/README.md) · `node scripts/workflows.mjs enable ai-shots`

Mark one line in the SRT. Get a board or a clip with edit points. Local planning is available. Paid images and video require separate approval.

> For this line only, show a toy figure hesitating to speak at a meeting. Give me a four-panel board and stop before generation.

### [Story film](../../04-故事短片/README.md)

[<img src="../../examples/gallery/potala.gif" width="176" alt="Story film">](../../examples/gallery/potala.mp4)

[Start here →](../../04-故事短片/README.md) · `node scripts/workflows.mjs enable story-film`

Bring a question. Get a narrated film, subtitles and an editable Blender project. Use a licensed recording or approve paid speech synthesis.

**Before a full production**　In the author’s AGY tests, one full run took about 10–12 hours and used roughly 50% of the Gemini Ultra 5x weekly quota. Length and revisions affect usage. You can start with just the topic or script.

Start a story in Claude Code, WorkBuddy, Cursor, Gemini CLI, Codex or AGY. Follow the host guide to identify the director, author and reviewer in separate chats. [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

> Make a vertical paper-set film about the walls of the Potala Palace. Let me approve the narration and scene stills before animation.

## Paperstage

[Papercraft in one take](../../05-纸艺长镜头/README.md)

Paperstage turns an existing voice track and matching SRT into an editable, single-take papercraft animation. It accepts native image tools, browser downloads and images supplied by the user. [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

Select a preview to download the full video with sound.

| The Jensen Huang Story · 48 s | Bitcoin and AI Cryptography Risks · 46.67 s | The Eisman Podcast · 16 s |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="230" alt="Paper folds open on the Jensen Huang story">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="230" alt="The camera travels through a papercraft Bitcoin scene">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="230" alt="A credit file and podcast elements unfold">](../../05-纸艺长镜头/examples/podcast.mp4) |

[Start here →](../../05-纸艺长镜头/README.md) · `node scripts/workflows.mjs enable paperstage`

Use up to 60 seconds of audio with matching SRT. Get an MP4 and an editable 3D set. Supply images or authorize an image budget.

> Keep my voice track and move through a paper world in one take. Fold up each scene on its cue and deliver the editable set.

Clip lengths are running times. Only the full story production has a measured time and quota estimate. Previews are for viewing. Check the license before reusing project files.

[All examples](../../examples/gallery/README.md)

## Installation and quick start

Install Node.js 22 or newer. Clone the repository and list the available workflows.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

Optional example for story films only. Use the corresponding command beside your chosen preview if you want the roles to appear in a new project chat.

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

[中文首页](../../README.md) · [22 skills](../skills.md) · [License](../../LICENSE)

Commercial use requires separate written permission. [Commercial use](../../docs/COMMERCIAL-LICENSE.md)
