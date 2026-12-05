# Agent Motion · Haz un vídeo con tu agente

Abre la carpeta completa en tu agente. Dile qué material tienes, qué debe ver el público y hasta dónde quieres llegar. Puedes pedir un solo plano.

## Elige una tarea

- **[Guardar un efecto](../../01-拆片建库/README.md)** — Estudia su entrada y salida, crea una plantilla y pruébala con otras palabras.
- **[Animar una explicación](../../02-口播动效/README.md)** — Conserva la voz y haz aparecer el dibujo justo cuando la persona lo menciona.
- **[Generar un plano](../../03-AI镜头生成/README.md)** — Decide quién hace qué, revisa el guion gráfico y deja que el modelo anime la escena.
- **Cortos narrativos · solo muestras.** El proceso está en revisión.


## Ejemplos

| Título reutilizable | Vídeo hablado · antes y después |
| --- | --- |
| [<img width="250" src="../../examples/gallery/orbit-original.gif" alt="Título reutilizable">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img width="250" src="../../examples/gallery/greening-compare.gif" alt="Vídeo hablado · antes y después">](../../examples/gallery/greening-compare.mp4) |
| **Plano generado** | **Corto narrativo · muestra** |
| [<img width="250" src="../../examples/gallery/meeting.gif" alt="Plano generado">](../../examples/gallery/meeting-17.mp4) | [<img width="250" src="../../examples/gallery/mail-rail.gif" alt="Corto narrativo · muestra">](../../examples/gallery/mail-rail.mp4) |

**Archivo de producción · vídeos finales y archivos del proyecto** · [《AI 带来的不只是提效》](../../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../../examples/originals/pdsa-cycle/README.md) · [Ver la galería](../../examples/gallery/README.md)

## Instalación e inicio rápido

Instala Node.js 22 o una versión posterior. Clona el repositorio y consulta los flujos disponibles.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

El primer comando añade las herramientas de animación para vídeos hablados al proyecto. El segundo instala lo necesario para trabajar con grabaciones reales y separar a la persona del fondo. En macOS también puedes abrir `start.command` y en Windows, `start.bat`.

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

Para instalar solo las dependencias de JavaScript, ejecuta `npm ci`. Para ver los ejemplos, inicia el servidor local y abre `http://127.0.0.1:8793/examples/gallery/`.

```sh
npm run serve
```

[中文首页 · 4 diagrams](../../README.md) · [11 skills](../skills.md) · [License](../../LICENSE)

El uso comercial requiere una autorización escrita por separado.
