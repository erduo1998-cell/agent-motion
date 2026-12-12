# Agent Motion · Créer une vidéo avec votre agent

Ouvrez tout le dossier dans votre agent. Expliquez ce que vous avez, ce que le public doit voir et à quel moment vous souhaitez vous arrêter. Un seul plan suffit pour commencer.

Choisissez librement parmi cinq parcours indépendants. Vous fixez le style, la durée et les combinaisons. L’agent conçoit, réalise, vérifie et corrige dans ce cadre. Une recherche de modèles donne seulement des pistes. Tout changement de style, ajout de parcours ou coût supplémentaire demande votre accord.

## Choisir une tâche

[Animer une explication](../../02-口播动效/README.md) · [Enregistrer un titre comme modèle](../../01-拆片建库/README.md) · [Plan de coupe](../../03-AI镜头生成/README.md) · [Court métrage](../../04-故事短片/README.md) · [Plan-séquence en papier](../../05-纸艺长镜头/README.md)

## Exemples

### [Animer une explication](../../02-口播动效/README.md)

[<img src="../../examples/gallery/greening-compare.gif" width="345" alt="Avant et après · sans son">](../../examples/gallery/greening-compare.mp4)

[Commencer →](../../02-口播动效/README.md) · `node scripts/workflows.mjs enable talk-motion`

Fournissez la vidéo et son SRT. Vous obtenez un extrait modifiable avec la voix d’origine. Le travail local peut se faire sans modèle ni génération payante.

> Comme dans la vidéo du jardin, passe de mon visage à une maquette 3D des lieux que je décris, révèle chaque zone au bon mot puis reviens à moi sans couper la voix.

- AI 带来的不只是提效 · [Voir](../../examples/originals/ai-beyond-efficiency/preview.mp4) · [Projet](../../examples/originals/ai-beyond-efficiency/README.md)
- PDSA 循环 · [Voir](../../examples/originals/pdsa-cycle/preview.mp4) · [Projet](../../examples/originals/pdsa-cycle/README.md)

### [Enregistrer un titre comme modèle](../../01-拆片建库/README.md)

[<img src="../../examples/gallery/orbit-original.gif" width="280" alt="Original → nouveau titre">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) [<img src="../../examples/gallery/orbit-changed.gif" width="280" alt="Original → nouveau titre">](../../01-拆片建库/examples/pulse-card/previews/replacement.mp4)

[Commencer →](../../01-拆片建库/README.md) · `node scripts/workflows.mjs enable template-library`

Un extrait autorisé et la phrase correspondante donnent un modèle modifiable et deux aperçus en local.

> Enregistre ce titre circulaire comme modèle. Garde son entrée et sa sortie, change le texte et la couleur puis montre les deux versions.

[Essayer cinq phrases](../../examples/series/README.md)

### [Plan de coupe](../../03-AI镜头生成/README.md)

[<img src="../../examples/gallery/meeting.gif" width="300" alt="Plan de coupe">](../../examples/gallery/meeting-17.mp4)

[Commencer →](../../03-AI镜头生成/README.md) · `node scripts/workflows.mjs enable ai-shots`

Indiquez une phrase du SRT pour obtenir un storyboard ou un plan avec ses points de coupe. Préparation locale, frais d’image et de vidéo à autoriser séparément.

> Pour cette phrase, montre une figurine qui hésite à parler en réunion. Livre quatre cases sans lancer la génération vidéo.

### [Court métrage](../../04-故事短片/README.md)

[<img src="../../examples/gallery/potala.gif" width="176" alt="Court métrage">](../../examples/gallery/potala.mp4)

[Commencer →](../../04-故事短片/README.md) · `node scripts/workflows.mjs enable story-film`

Partez d’une question pour obtenir le film sonore, les sous-titres et le projet Blender modifiable. Apportez une voix enregistrée avec autorisation ou validez le coût de la synthèse.

**Avant de lancer la production**　Dans les essais de l’auteur avec AGY, un film complet a demandé de 10 à 12 heures et environ 50 % du quota hebdomadaire de Gemini Ultra 5x. La durée du film et les retouches influent sur la consommation. Vous pouvez commencer par le sujet ou le texte seul.

Pour réaliser un court métrage avec Claude Code, WorkBuddy, Cursor, Gemini CLI, Codex ou AGY, ouvrez des conversations distinctes pour la direction, la production et la relecture. [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

> Réalise un court métrage vertical en décors de papier sur les murs du Potala. Fais-moi valider le texte et une image par scène avant l’animation.

## Paperstage

[Plan-séquence en papier](../../05-纸艺长镜头/README.md)

Paperstage transforme une voix et son SRT en animation de papier réalisée en plan-séquence. Il accepte la génération intégrée, les téléchargements Web et les images fournies par l’utilisateur. [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

Cliquez sur un aperçu pour télécharger la vidéo complète avec le son.

| L’affaire Jensen Huang · 48 s | Bitcoin et risques cryptographiques liés à l’IA · 46,67 s | Le podcast d’Eisman · 16 s |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="280" alt="Des pages en papier se déplient sur l’affaire Jensen Huang">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="280" alt="La caméra traverse un décor Bitcoin en papier">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="280" alt="Un dossier de crédit et les éléments du podcast se déplient">](../../05-纸艺长镜头/examples/podcast.mp4) |

[Commencer →](../../05-纸艺长镜头/README.md) · `node scripts/workflows.mjs enable paperstage`

Jusqu’à 60 secondes de voix avec le SRT correspondant. Livraison du MP4 et du décor 3D modifiable. Fournissez les images ou autorisez leur coût.

> Garde ma voix et parcours le décor de papier en un seul plan. Déplie chaque scène au bon moment et livre le décor modifiable.

Les durées indiquées sont celles des extraits. Seule la production complète du court métrage a fait l’objet de mesures de temps et de quota. Les vidéos sont réservées au visionnage. Consultez la licence des projets.

[Voir la galerie](../../examples/gallery/README.md)

## Installation et démarrage rapide

Installez Node.js 22 ou une version ultérieure. Clonez le dépôt et affichez les parcours disponibles.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

Exemple facultatif pour le court métrage. Pour afficher les rôles dans une nouvelle conversation, utilisez la commande placée près de l’aperçu choisi.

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

[中文首页](../../README.md) · [22 compétences](../skills.md) · [License](../../LICENSE)

Un usage commercial exige une autorisation écrite distincte. [Usage commercial](../../docs/COMMERCIAL-LICENSE.md)
