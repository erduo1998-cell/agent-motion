# Agent Motion · Créer une vidéo avec votre agent

Ouvrez tout le dossier dans votre agent. Expliquez ce que vous avez, ce que le public doit voir et à quel moment vous souhaitez vous arrêter. Un seul plan suffit pour commencer.

## Choisir une tâche

- **[Garder un effet](../../01-拆片建库/README.md)** — Observez son entrée et sa sortie, faites-en un modèle et essayez de changer le texte.
- **[Animer une explication](../../02-口播动效/README.md)** — Gardez la voix et faites apparaître le dessin au moment où la personne en parle.
- **[Générer un plan](../../03-AI镜头生成/README.md)** — Décidez qui fait quoi, examinez le storyboard puis demandez au modèle de jouer la scène.
- **Courts métrages · exemples uniquement.** Le processus est en cours de révision.


## Exemples

| Titre réutilisable | Face caméra · avant et après |
| --- | --- |
| [<img width="250" src="../../examples/gallery/orbit-original.gif" alt="Titre réutilisable">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img width="250" src="../../examples/gallery/greening-compare.gif" alt="Face caméra · avant et après">](../../examples/gallery/greening-compare.mp4) |
| **Plan généré** | **Court métrage · aperçu** |
| [<img width="250" src="../../examples/gallery/meeting.gif" alt="Plan généré">](../../examples/gallery/meeting-17.mp4) | [<img width="250" src="../../examples/gallery/mail-rail.gif" alt="Court métrage · aperçu">](../../examples/gallery/mail-rail.mp4) |

**Archives de production · extraits montés et fichiers du projet** · [《AI 带来的不只是提效》](../../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../../examples/originals/pdsa-cycle/README.md) · [Voir la galerie](../../examples/gallery/README.md)

## Installation et démarrage rapide

Installez Node.js 22 ou une version ultérieure. Clonez le dépôt et affichez les parcours disponibles.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

La première commande ajoute au projet les outils pour la vidéo face caméra. La seconde installe de quoi travailler sur une prise de vues réelle et détourer la personne. Vous pouvez aussi ouvrir `start.command` sur macOS ou `start.bat` sur Windows.

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

Pour installer seulement les dépendances JavaScript, lancez `npm ci`. Pour voir les exemples, démarrez le serveur local puis ouvrez `http://127.0.0.1:8793/examples/gallery/`.

```sh
npm run serve
```

[中文首页 · 4 diagrams](../../README.md) · [11 skills](../skills.md) · [License](../../LICENSE)

Un usage commercial exige une autorisation écrite distincte.
