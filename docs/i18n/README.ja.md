# Agent Motion · エージェントと動画を作る

フォルダーごとエージェントで開き、手元の素材、見せたい場面、どこまで作るかを伝えます。一つのカットからでも始められます。

## 作りたいものを選ぶ

- **[動きを型にする](../../01-拆片建库/README.md)** — 見本の動きが始まる所から終わる所まで調べ、文字を替えて使える型を作ります。
- **[話に合わせて動かす](../../02-口播动效/README.md)** — 元の声を残し、その言葉が出た瞬間に文字や図を動かします。
- **[短いカットを作る](../../03-AI镜头生成/README.md)** — だれが何をするか決めて絵コンテを確認し、動画モデルに演じてもらいます。
- **物語の短編は見本のみ。** 制作手順は現在更新中です。


## 作例

| 文字を差し替えられるタイトル | 話している映像の加工前と加工後 |
| --- | --- |
| [<img width="250" src="../../examples/gallery/orbit-original.gif" alt="文字を差し替えられるタイトル">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img width="250" src="../../examples/gallery/greening-compare.gif" alt="話している映像の加工前と加工後">](../../examples/gallery/greening-compare.mp4) |
| **生成したカット** | **短編の見本** |
| [<img width="250" src="../../examples/gallery/meeting.gif" alt="生成したカット">](../../examples/gallery/meeting-17.mp4) | [<img width="250" src="../../examples/gallery/mail-rail.gif" alt="短編の見本">](../../examples/gallery/mail-rail.mp4) |

**制作アーカイブに保存した完成映像とプロジェクトファイル** · [《AI 带来的不只是提效》](../../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../../examples/originals/pdsa-cycle/README.md) · [作例一覧](../../examples/gallery/README.md)

## インストールと使い方

Node.js 22 以降を用意してください。次のコマンドでリポジトリを取得し、使える制作手順を表示します。

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

1 行目でトーク動画用のスキルをこのプロジェクトに追加します。2 行目は人物の切り抜きなど、実写を扱う道具のインストールです。macOS では `start.command`、Windows では `start.bat` をダブルクリックしてもインストールできます。

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

JavaScript の依存関係だけを入れる場合は `npm ci` を使います。作例を見るにはサーバーを起動し、ブラウザーで次のアドレスを開いてください。 `http://127.0.0.1:8793/examples/gallery/`.

```sh
npm run serve
```

[中文首页 · 4 diagrams](../../README.md) · [11 skills](../skills.md) · [License](../../LICENSE)

商用利用には別途書面による許可が必要です。
