# Agent Motion · Haz un vídeo con tu agente

Abre la carpeta completa en tu agente. Dile qué material tienes, qué debe ver el público y hasta dónde quieres llegar. Puedes pedir un solo plano.

Para hacer un corto con Claude Code, WorkBuddy, Cursor, Gemini CLI, Codex o AGY, abre conversaciones distintas para la dirección, la producción y la revisión. [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

Una plantilla editable ahorra trabajo de animación. Aún queda decidir qué imagen acompaña cada frase. La biblioteca guarda lo que se dijo, por qué funcionó la imagen y cuándo sirve. El agente consulta la biblioteca en cada tramo. Adapta una plantilla, envía una acción a la planificación de tomas con IA o crea un gráfico a medida, por ejemplo para cifras o citas exactas. [Prueba con cinco frases](../../examples/series/README.md).

## Elige una tarea

- **[Guardar un efecto](../../01-拆片建库/README.md)** — Estudia su entrada y salida, crea una plantilla y pruébala con otras palabras.
- **[Animar una explicación](../../02-口播动效/README.md)** — Conserva la voz y haz aparecer el dibujo justo cuando la persona lo menciona.
- **[Generar un plano](../../03-AI镜头生成/README.md)** — Decide quién hace qué, revisa el guion gráfico y deja que el modelo anime la escena.
- **[Hacer un corto narrativo](../../04-故事短片/README.md)** — Empieza con una pregunta. Revisa la narración y una imagen de cada escena antes de que el equipo anime y filme en Blender.

**Antes de producir un corto completo**　En las pruebas del autor con AGY, una producción completa llevó entre 10 y 12 horas y consumió cerca del 50 % de la cuota semanal de Gemini Ultra 5x. La duración y las revisiones influyen en el consumo. Puedes empezar solo por el tema o el guion.


## Ejemplos

| Título reutilizable | Vídeo hablado · antes y después |
| --- | --- |
| [<img width="250" src="../../examples/gallery/orbit-original.gif" alt="Título reutilizable">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) | [<img width="250" src="../../examples/gallery/greening-compare.gif" alt="Vídeo hablado · antes y después">](../../examples/gallery/greening-compare.mp4) |
| **Plano generado** | **Corto · Palacio de Potala** |
| [<img width="250" src="../../examples/gallery/meeting.gif" alt="Plano generado">](../../examples/gallery/meeting-17.mp4) | [<img width="145" src="../../examples/gallery/potala.gif" alt="Corto · Palacio de Potala">](../../examples/gallery/potala.mp4) |

**Archivo de producción · vídeos finales y archivos del proyecto** · [《AI 带来的不只是提效》](../../examples/originals/ai-beyond-efficiency/README.md) · [《PDSA 循环》](../../examples/originals/pdsa-cycle/README.md) · [Ver la galería](../../examples/gallery/README.md)

## Instalación e inicio rápido

Instala Node.js 22 o una versión posterior. Clona el repositorio y consulta los flujos disponibles.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

Consulta las funciones del equipo del corto y actívalas en este proyecto.

```sh
node scripts/workflows.mjs show story-film
node scripts/workflows.mjs enable story-film
```

En Windows y Linux, abre el repositorio con tu propio agente de programación. Pídele que instale las herramientas del flujo elegido, resuelva los problemas de tu equipo y ejecute uno de los ejemplos incluidos.

El primer comando añade las herramientas de animación para vídeos hablados al proyecto. El segundo instala lo necesario para trabajar con grabaciones reales y separar a la persona del fondo. En macOS también puedes abrir `start.command` y en Windows, `start.bat`.

```sh
node scripts/workflows.mjs enable talk-motion
npm run onboard
```

Para instalar solo las dependencias de JavaScript, ejecuta `npm ci`. Para ver los ejemplos, inicia el servidor local y abre `http://127.0.0.1:8793/examples/gallery/`.

```sh
npm run serve
```

[中文首页 · 4 diagrams](../../README.md) · [21 habilidades](../skills.md) · [License](../../LICENSE)

El uso comercial requiere una autorización escrita por separado.

## Paperstage

Paperstage convierte una locución con su SRT en una animación de papel en plano secuencia. Admite herramientas de generación integradas, descargas web e imágenes entregadas por el usuario. [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

Selecciona una vista previa para descargar el vídeo completo con sonido.

| El caso de Jensen Huang · 48 s | Bitcoin y los riesgos criptográficos de la IA · 46,67 s | El pódcast de Eisman · 16 s |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="280" alt="Las páginas de papel se despliegan en el caso de Jensen Huang">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="280" alt="La cámara recorre una escena de Bitcoin hecha de papel">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="280" alt="Se despliegan un expediente de crédito y los elementos del pódcast">](../../05-纸艺长镜头/examples/podcast.mp4) |

`node scripts/workflows.mjs enable paperstage`
