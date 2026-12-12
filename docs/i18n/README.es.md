# Agent Motion · Haz un vídeo con tu agente

Abre la carpeta completa en tu agente. Dile qué material tienes, qué debe ver el público y hasta dónde quieres llegar. Puedes pedir un solo plano.

Elige cualquiera de los cinco flujos independientes. Tú decides el estilo, el tramo y qué combinar. El agente diseña, produce, revisa y corrige dentro de ese encargo. Consultar la biblioteca solo da sugerencias. Cambiar de estilo, añadir un flujo o asumir otro coste requiere tu permiso.

## Elige una tarea

[Animar una explicación](../../02-口播动效/README.md) · [Guardar un título como plantilla](../../01-拆片建库/README.md) · [Plano de apoyo](../../03-AI镜头生成/README.md) · [Corto](../../04-故事短片/README.md) · [Papel en plano secuencia](../../05-纸艺长镜头/README.md)

## Ejemplos

### [Animar una explicación](../../02-口播动效/README.md)

[<img src="../../examples/gallery/greening-compare.gif" width="345" alt="Antes y después · sin sonido">](../../examples/gallery/greening-compare.mp4)

[Empezar →](../../02-口播动效/README.md) · `node scripts/workflows.mjs enable talk-motion`

Trae el vídeo y su SRT. Recibirás un tramo editable con tu voz. Puedes hacerlo en local sin plantillas ni generación de pago.

> Como en el ejemplo del jardín, pasa de mi rostro a una maqueta 3D del espacio que describo. Muestra cada zona cuando la nombre y vuelve a mí sin cortar la voz.

- AI 带来的不只是提效 · [Ver](../../examples/originals/ai-beyond-efficiency/preview.mp4) · [Proyecto](../../examples/originals/ai-beyond-efficiency/README.md)
- PDSA 循环 · [Ver](../../examples/originals/pdsa-cycle/preview.mp4) · [Proyecto](../../examples/originals/pdsa-cycle/README.md)

### [Guardar un título como plantilla](../../01-拆片建库/README.md)

[<img src="../../examples/gallery/orbit-original.gif" width="280" alt="Original → título nuevo">](../../01-拆片建库/examples/pulse-card/previews/original.mp4) [<img src="../../examples/gallery/orbit-changed.gif" width="280" alt="Original → título nuevo">](../../01-拆片建库/examples/pulse-card/previews/replacement.mp4)

[Empezar →](../../01-拆片建库/README.md) · `node scripts/workflows.mjs enable template-library`

Con un fragmento autorizado y la frase original obtienes una plantilla editable y dos vistas previas locales.

> Guarda este título circular como plantilla. Conserva la entrada y la salida, cambia el texto y el color y enséñame ambas versiones.

[Prueba con cinco frases](../../examples/series/README.md)

### [Plano de apoyo](../../03-AI镜头生成/README.md)

[<img src="../../examples/gallery/meeting.gif" width="300" alt="Plano de apoyo">](../../examples/gallery/meeting-17.mp4)

[Empezar →](../../03-AI镜头生成/README.md) · `node scripts/workflows.mjs enable ai-shots`

Marca una frase en el SRT. Pide el guion gráfico o el plano con sus cortes. La planificación es local. Aprueba por separado los costes de imagen y vídeo.

> Solo para esta frase, muestra una figura de juguete que duda antes de hablar en la reunión. Dame cuatro viñetas sin generar vídeo.

### [Corto](../../04-故事短片/README.md)

[<img src="../../examples/gallery/potala.gif" width="176" alt="Corto">](../../examples/gallery/potala.mp4)

[Empezar →](../../04-故事短片/README.md) · `node scripts/workflows.mjs enable story-film`

Trae una pregunta. Recibe el corto narrado, los subtítulos y el proyecto editable de Blender. Aporta una grabación autorizada o aprueba la síntesis de pago.

**Antes de producir un corto completo**　En las pruebas del autor con AGY, una producción completa llevó entre 10 y 12 horas y consumió cerca del 50 % de la cuota semanal de Gemini Ultra 5x. La duración y las revisiones influyen en el consumo. Puedes empezar solo por el tema o el guion.

Para hacer un corto con Claude Code, WorkBuddy, Cursor, Gemini CLI, Codex o AGY, abre conversaciones distintas para la dirección, la producción y la revisión. [Claude Code · WorkBuddy · Cursor · Gemini CLI](../../04-故事短片/HOSTS.md)

> Haz un corto vertical con decorados de papel sobre los muros del Potala. Quiero revisar la narración y una imagen por escena antes de animar.

## Paperstage

[Papel en plano secuencia](../../05-纸艺长镜头/README.md)

Paperstage convierte una locución con su SRT en una animación de papel en plano secuencia. Admite herramientas de generación integradas, descargas web e imágenes entregadas por el usuario. [Paperstage](../../05-纸艺长镜头/README.md) · [Examples](../../05-纸艺长镜头/examples/README.md)

Selecciona una vista previa para descargar el vídeo completo con sonido.

| El caso de Jensen Huang · 48 s | Bitcoin y los riesgos criptográficos de la IA · 46,67 s | El pódcast de Eisman · 16 s |
| --- | --- | --- |
| [<img src="../../05-纸艺长镜头/examples/jensen-huang-preview.gif" width="230" alt="Las páginas de papel se despliegan en el caso de Jensen Huang">](../../05-纸艺长镜头/examples/jensen-huang.mp4) | [<img src="../../05-纸艺长镜头/examples/bitcoin-preview.gif" width="230" alt="La cámara recorre una escena de Bitcoin hecha de papel">](../../05-纸艺长镜头/examples/bitcoin.mp4) | [<img src="../../05-纸艺长镜头/examples/podcast-preview.gif" width="230" alt="Se despliegan un expediente de crédito y los elementos del pódcast">](../../05-纸艺长镜头/examples/podcast.mp4) |

[Empezar →](../../05-纸艺长镜头/README.md) · `node scripts/workflows.mjs enable paperstage`

Hasta 60 segundos de audio con su SRT. Recibe un MP4 y el escenario 3D editable. Aporta imágenes o autoriza su coste.

> Mantén mi voz y recorre el mundo de papel en un solo plano. Despliega cada escena al oír la frase correspondiente y entrégame el escenario editable.

Los segundos indican la duración de los vídeos. Solo se midieron el tiempo y la cuota de producción de un corto completo. Los vídeos son de exhibición. Consulta la licencia antes de reutilizar archivos.

[Ver la galería](../../examples/gallery/README.md)

## Instalación e inicio rápido

Instala Node.js 22 o una versión posterior. Clona el repositorio y consulta los flujos disponibles.

```sh
git clone https://github.com/erduo1998-cell/agent-motion.git
cd agent-motion
node scripts/workflows.mjs list
```

Ejemplo opcional para el corto. Para ver las funciones en una conversación nueva, usa el comando que aparece junto al ejemplo elegido.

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

[中文首页](../../README.md) · [22 habilidades](../skills.md) · [License](../../LICENSE)

El uso comercial requiere una autorización escrita por separado. [Uso comercial](../../docs/COMMERCIAL-LICENSE.md)
