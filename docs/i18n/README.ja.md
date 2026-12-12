# Agent Motion · エージェントと動画を作る

フォルダーごとエージェントで開き、手元の素材、見せたい場面、どこまで作るかを伝えます。一つのカットからでも始められます。

5 つの制作方法はそれぞれ独立しています。作風、対象区間、組み合わせはあなたが決め、エージェントがその範囲で設計・制作・確認・修正します。検索で出たテンプレートは候補です。作風の変更、別の工程の追加、追加料金には事前の同意が必要です。

## 作りたいものを選ぶ

[話に合わせて動かす](../../02-口播动效/README.md) · [見出しの動きを型にする](../../01-拆片建库/README.md) · [差し込み映像](../../03-AI镜头生成/README.md) · [短編映画](../../04-故事短片/README.md) · [紙の世界をワンカットで](../../05-纸艺长镜头/README.md)

## 作例

### [話に合わせて動かす](../../02-口播动效/README.md)

[<img src="../../examples/gallery/greening-compare.gif" width="345" alt="元映像と完成版・無音">](../../examples/gallery/greening-compare.mp4)

[制作を始める →](../../02-口播动效/README.md) · `node scripts/workflows.mjs enable talk-motion`

元動画と同じ版の SRT から、声を残した編集可能な映像を作ります。テンプレートも有料生成も使わずに制作できます。

> 庭園の作例のように、私が配置を説明する部分だけ人物から立体模型に切り替え、声に合わせて各場所を示し、元の人物に戻してください。

- AI 带来的不只是提效 · [完成映像](../../examples/originals/ai-beyond-efficiency/preview.mp4) · [プロジェクト](../../examples/originals/ai-beyond-efficiency/README.md)
- PDSA 循环 · [完成映像](../../examples/originals/pdsa-cycle/preview.mp4) · [プロジェクト](../../examples/originals/pdsa-cycle/README.md)

### [見出しの動きを型にする](../../01-拆片建库/README.md)

[<img src="../../examples/gallery/orbit-original.gif" width="280" alt="元の見出し → 差し替え後">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) [<img src="../../examples/gallery/orbit-changed.gif" width="280" alt="元の見出し → 差し替え後">](../../01-拆片建库/examples/pulse-card/previews/replacement.mp4)

[制作を始める →](../../01-拆片建库/README.md) · `node scripts/workflows.mjs enable template-library`

使用許可のある映像とせりふから、編集可能なテンプレートと 2 種類のプレビューをローカルで作ります。

> この円形タイトルの登場と退場の動きを残してテンプレートにし、文字と色を変えて両方を見せてください。

[5 文で試す](../../examples/series/README.md)

### [差し込み映像](../../03-AI镜头生成/README.md)

[<img src="../../examples/gallery/meeting.gif" width="300" alt="差し込み映像">](../../examples/gallery/meeting-17.mp4)

[制作を始める →](../../03-AI镜头生成/README.md) · `node scripts/workflows.mjs enable ai-shots`

SRT で一文を指定すれば、絵コンテや編集点付きの映像を受け取れます。設計はローカルで行い、有料の画像と動画は別々に承認します。

> この一文だけ、会議で発言をためらうブロック人形を 4 コマの絵コンテにしてください。動画生成はまだ行わないでください。

### [短編映画](../../04-故事短片/README.md)

[<img src="../../examples/gallery/potala.gif" width="176" alt="短編映画">](../../examples/gallery/potala.mp4)

[制作を始める →](../../04-故事短片/README.md) · `node scripts/workflows.mjs enable story-film`

一つの問いから、声と字幕付きの短編、編集できる Blender プロジェクトを作ります。許可済みの録音を使うか、有料の音声合成を承認します。

**一本まるごと制作する前に**　作者が AGY で実測したところ、一本の制作に約 10〜12 時間かかり、Gemini Ultra 5x の週間利用枠を約 50% 消費しました。尺や修正回数で変わります。まずは企画や原稿だけでも依頼できます。

Claude Code、WorkBuddy、Cursor、Gemini CLI、Codex、AGY で短編を制作できます。監督・作者・レビュー担当は別々の会話で作業します。 [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

> ポタラ宮の壁を題材に、紙のセットを使った縦型短編を作ってください。動画にする前にナレーション原稿と各場面の静止画を確認します。

## Paperstage

[紙の世界をワンカットで](../../05-纸艺长镜头/README.md)

Paperstage は、既存の音声と同じ版の SRT から、一続きのカメラで進む紙細工アニメーションを制作します。内蔵の画像生成、ブラウザーからのダウンロード、ユーザーが用意した画像に対応します。 [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

プレビューから音声付きの完全版をダウンロードできます。

| ジェンスン・フアンの一件 · 48秒 | ビットコインとAIの暗号リスク · 46.67秒 | アイスマンのポッドキャスト · 16秒 |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="280" alt="紙のページが立ち上がり、ジェンスン・フアンの話が始まる">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="280" alt="ビットコインの紙細工の中をカメラが進む">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="280" alt="融資資料とポッドキャストの小道具が順に立ち上がる">](../../05-纸艺长镜头/examples/podcast.mp4) |

[制作を始める →](../../05-纸艺长镜头/README.md) · `node scripts/workflows.mjs enable paperstage`

60 秒以内の音声と同じ版の SRT から、MP4 と編集可能な立体セットを作ります。画像を提供するか、生成費用を承認してください。

> 私の声を残し、紙の世界をワンカットで進みながら、話に合わせて紙の場面を起こしてください。編集できるセットも納品してください。

秒数は映像の長さです。制作時間と利用枠の実測値があるのは短編全体のみです。作例は視聴用です。プロジェクトの再利用には各ライセンスをご確認ください。

[作例一覧](../../examples/gallery/README.md)

## インストールと使い方

Node.js 22 以降を用意してください。次のコマンドでリポジトリを取得し、使える制作手順を表示します。

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

以下は短編を選んだ場合の例です。新しい会話のスキル一覧に表示したい場合のみ、選んだ作例の横のコマンドを使います。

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

[中文首页](../../README.md) · [22 のスキル](../skills.md) · [License](../../LICENSE)

商用利用には別途書面による許可が必要です。 [商用利用](../../docs/COMMERCIAL-LICENSE.md)
