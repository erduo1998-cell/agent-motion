# Agent Motion · Créer une vidéo avec votre agent

Ouvrez tout le dossier dans votre agent. Expliquez ce que vous avez, ce que le public doit voir et à quel moment vous souhaitez vous arrêter. Un seul plan suffit pour commencer.

Pour réaliser un court métrage avec Claude Code, WorkBuddy, Cursor, Gemini CLI, Codex ou AGY, ouvrez des conversations distinctes pour la direction, la production et la relecture. [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

Un modèle modifiable fait gagner du temps. Encore faut-il savoir quelle image va avec chaque phrase. La bibliothèque garde la phrase, le rôle de l’image et les situations où elle fonctionne. Votre agent la consulte pour chaque passage. Il adapte un modèle, transmet une action à la préparation d’un plan IA ou crée une image sur mesure, par exemple pour des chiffres exacts ou une citation. [Essayer les cinq phrases](../../examples/series/README.md).

## Choisir une tâche

- **[Garder un effet](../../01-拆片建库/README.md)** — Observez son entrée et sa sortie, faites-en un modèle et essayez de changer le texte.
- **[Animer une explication](../../02-口播动效/README.md)** — Gardez la voix et faites apparaître le dessin au moment où la personne en parle.
- **[Générer un plan](../../03-AI镜头生成/README.md)** — Décidez qui fait quoi, examinez le storyboard puis demandez au modèle de jouer la scène.
- **[Réaliser un court métrage](../../04-故事短片/README.md)** — Partez d’une question. Validez le texte de la voix off et une image de chaque scène avant que l’équipe anime et filme dans Blender.

**Avant de lancer la production**　Dans les essais de l’auteur avec AGY, un film complet a demandé de 10 à 12 heures et environ 50 % du quota hebdomadaire de Gemini Ultra 5x. La durée du film et les retouches influent sur la consommation. Vous pouvez commencer par le sujet ou le texte seul.


## Exemples

| Titre réutilisable | Face caméra · avant et après |
| --- | --- |
| [<img width="250" src="../../examples/gallery/orbit-original.gif" alt="Titre réutilisable">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img width="250" src="../../examples/gallery/greening-compare.gif" alt="Face caméra · avant et après">](../../examples/gallery/greening-compare.mp4) |
| **Plan généré** | **Court métrage · palais du Potala** |
| [<img width="250" src="../../examples/gallery/meeting.gif" alt="Plan généré">](../../examples/gallery/meeting-17.mp4) | [<img width="145" src="../../examples/gallery/potala.gif" alt="Court métrage · palais du Potala">](../../examples/gallery/potala.mp4) |

**Archives de production · extraits montés et fichiers du projet** · [《AI 带来的不只是提效》](../../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../../examples/originals/pdsa-cycle/README.md) · [Voir la galerie](../../examples/gallery/README.md)

## Installation et démarrage rapide

Installez Node.js 22 ou une version ultérieure. Clonez le dépôt et affichez les parcours disponibles.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

Affichez les rôles de l’équipe et activez-les dans ce projet.

```sh
node scripts/workflows.mjs show story-film
node scripts/workflows.mjs enable story-film
```

Sous Windows et Linux, ouvrez ce dépôt avec votre propre agent de programmation. Demandez-lui d’installer les outils du parcours choisi, de corriger les erreurs propres à votre machine et de lancer un exemple fourni.

La première commande ajoute au projet les outils pour la vidéo face caméra. La seconde installe de quoi travailler sur une prise de vues réelle et détourer la personne. Vous pouvez aussi ouvrir `start.command` sur macOS ou `start.bat` sur Windows.

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

Pour installer seulement les dépendances JavaScript, lancez `npm ci`. Pour voir les exemples, démarrez le serveur local puis ouvrez `http://127.0.0.1:8793/examples/gallery/`.

```sh
npm run serve
```

[中文首页 · 4 diagrams](../../README.md) · [21 compétences](../skills.md) · [License](../../LICENSE)

Un usage commercial exige une autorisation écrite distincte.

## Paperstage

Paperstage transforme une voix et son SRT en animation de papier réalisée en plan-séquence. Il accepte la génération intégrée, les téléchargements Web et les images fournies par l’utilisateur. [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

Cliquez sur un aperçu pour télécharger la vidéo complète avec le son.

| L’affaire Jensen Huang · 48 s | Bitcoin et risques cryptographiques liés à l’IA · 46,67 s | Le podcast d’Eisman · 16 s |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="280" alt="Des pages en papier se déplient sur l’affaire Jensen Huang">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="280" alt="La caméra traverse un décor Bitcoin en papier">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="280" alt="Un dossier de crédit et les éléments du podcast se déplient">](../../05-纸艺长镜头/examples/podcast.mp4) |

`node scripts/workflows.mjs enable paperstage`
