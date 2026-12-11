# Agent Motion · エージェントと動画を作る

フォルダーごとエージェントで開き、手元の素材、見せたい場面、どこまで作るかを伝えます。一つのカットからでも始められます。

Claude Code、WorkBuddy、Cursor、Gemini CLI、Codex、AGY で短編を制作できます。監督・作者・レビュー担当は別々の会話で作業します。 [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

テンプレートなら文字や画像を差し替えられます。どの話にどの画が合うかは、別に考える必要があります。ライブラリには元のせりふと、画が伝わった理由、使える条件も残します。エージェントは新しい話を区切って検索し、合う型は差し替え、動作を見せる場面はAIショットの企画へ渡し、正確な数値や出典が必要な画は個別に作ります。[5つのせりふで試す](../../examples/series/README.md)。

## 作りたいものを選ぶ

- **[動きを型にする](../../01-拆片建库/README.md)** — 見本の動きが始まる所から終わる所まで調べ、文字を替えて使える型を作ります。
- **[話に合わせて動かす](../../02-口播动效/README.md)** — 元の声を残し、その言葉が出た瞬間に文字や図を動かします。
- **[短いカットを作る](../../03-AI镜头生成/README.md)** — だれが何をするか決めて絵コンテを確認し、動画モデルに演じてもらいます。
- **[物語の短編を作る](../../04-故事短片/README.md)** — 問いを一つ決め、ナレーション原稿と各場面の静止画を確認します。制作チームが Blender で動きを付け、撮影します。

**一本まるごと制作する前に**　作者が AGY で実測したところ、一本の制作に約 10〜12 時間かかり、Gemini Ultra 5x の週間利用枠を約 50% 消費しました。尺や修正回数で変わります。まずは企画や原稿だけでも依頼できます。


## 作例

| 文字を差し替えられるタイトル | 話している映像の加工前と加工後 |
| --- | --- |
| [<img width="250" src="../../examples/gallery/orbit-original.gif" alt="文字を差し替えられるタイトル">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img width="250" src="../../examples/gallery/greening-compare.gif" alt="話している映像の加工前と加工後">](../../examples/gallery/greening-compare.mp4) |
| **生成したカット** | **短編・ポタラ宮** |
| [<img width="250" src="../../examples/gallery/meeting.gif" alt="生成したカット">](../../examples/gallery/meeting-17.mp4) | [<img width="145" src="../../examples/gallery/potala.gif" alt="短編・ポタラ宮">](../../examples/gallery/potala.mp4) |

**制作アーカイブに保存した完成映像とプロジェクトファイル** · [《AI 带来的不只是提效》](../../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../../examples/originals/pdsa-cycle/README.md) · [作例一覧](../../examples/gallery/README.md)

## インストールと使い方

Node.js 22 以降を用意してください。次のコマンドでリポジトリを取得し、使える制作手順を表示します。

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

短編制作の担当を確認し、このプロジェクトで使えるようにします。

```sh
node scripts/workflows.mjs show story-film
node scripts/workflows.mjs enable story-film
```

Windows・Linux では、お使いの PC のコーディングエージェントでこのリポジトリを開いてください。選んだ工程に必要なツールの導入、環境に応じた修正、同梱サンプルの動作確認をエージェントに依頼します。

1 行目でトーク動画用のスキルをこのプロジェクトに追加します。2 行目は人物の切り抜きなど、実写を扱う道具のインストールです。macOS では `start.command`、Windows では `start.bat` をダブルクリックしてもインストールできます。

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

JavaScript の依存関係だけを入れる場合は `npm ci` を使います。作例を見るにはサーバーを起動し、ブラウザーで次のアドレスを開いてください。 `http://127.0.0.1:8793/examples/gallery/`.

```sh
npm run serve
```

[中文首页 · 4 diagrams](../../README.md) · [21 のスキル](../skills.md) · [License](../../LICENSE)

商用利用には別途書面による許可が必要です。

## Paperstage

Paperstage は、既存の音声と同じ版の SRT から、一続きのカメラで進む紙細工アニメーションを制作します。内蔵の画像生成、ブラウザーからのダウンロード、ユーザーが用意した画像に対応します。 [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

プレビューから音声付きの完全版をダウンロードできます。

| ジェンスン・フアンの一件 · 48秒 | ビットコインとAIの暗号リスク · 46.67秒 | アイスマンのポッドキャスト · 16秒 |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="280" alt="紙のページが立ち上がり、ジェンスン・フアンの話が始まる">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="280" alt="ビットコインの紙細工の中をカメラが進む">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="280" alt="融資資料とポッドキャストの小道具が順に立ち上がる">](../../05-纸艺长镜头/examples/podcast.mp4) |

`node scripts/workflows.mjs enable paperstage`
