# Third-party notices

The custom Motion Craft Community License 1.0 at the repository root applies to project-owned code, Skills, documentation, original teaching illustrations and reference analysis. Commercial use requires separate written authorization. It does not relicense third-party dependencies, fonts, reference works, or demonstration footage.

| Component | License / source | Distribution |
| --- | --- | --- |
| Three.js | MIT; see `node_modules/three/LICENSE` after `npm ci` | Installed from the locked npm package |
| Playwright Core | Apache-2.0; see `node_modules/playwright-core/LICENSE` and `NOTICE` | Installed from the locked npm package |
| Chromium | Chromium and component notices | Downloaded separately by browser setup |
| FFmpeg / FFprobe | Existing user build, or conda-forge FFmpeg 8.0.1 GPL variant; retain its license and dependency notices | Invoked as external programs. Missing tools are installed into `.runtime/media`; no binaries bundled in the source distribution |
| uv / managed Python | uv upstream MIT / Apache-2.0 and the downloaded Python distribution's own notices | Pinned official uv download; private runtime in `.runtime/` and `.venv/` |
| Micromamba | Upstream BSD-3-Clause and component notices | Pinned official download used only to create the project-local media environment from conda-forge |
| NumPy / ONNX Runtime | NumPy BSD-3-Clause; ONNX Runtime MIT; transitive packages retain their notices | Installed into the private Python environment |
| Robust Video Matting (RVM) | [Upstream GPL-3.0 license](https://github.com/PeterL1n/RobustVideoMatting/blob/53d74c6826735f01f4406b5ca9075eee27bec094/LICENSE); no separate permissive weight license was found | Official MobileNetV3 FP32 ONNX download, SHA-256 checked. Model and license cached separately under `.runtime/models`; weights are not shipped in this repository |
| Font library | SIL Open Font License 1.1; each family's `OFL.txt` | Original font files, source manifest and notices retained under `reference-library/typography` |
| Renderer used by the two original production shots | Bundled ff-tracking backend under MIT. Cargo dependencies retain their own licenses. | [Renderer source and revision](examples/originals/pdsa-cycle/引擎/upstream.lock.json) · [MIT notice](examples/originals/pdsa-cycle/引擎/ff-tracking/LICENSE) |
| PDSA font and soundtrack | IBM Plex Mono Light under OFL 1.1. The PDSA mix uses four CC0 sound sources. | [Font notice](examples/originals/pdsa-cycle/字体/IBMPlexMono-OFL.txt) · [Sound credits and scope](examples/originals/pdsa-cycle/README.md) |
| Gallery previews | [Viewing scope](examples/gallery/README.md) | Selected creator-authorized video excerpts. No license to redistribute the source footage, distinctive characters or third-party marks is granted. |
| Local production tools | Blender (GPL), Pillow (HPND), FFmpeg and FFprobe (individual build licenses) | Where used these are installed and invoked separately. |
| Hosted image, voice and video providers | Provider terms apply | Credentials, voices and hosted model weights are supplied separately by each creator. |

The silent greenery comparison MP4 is the same face-blurred file previously approved for public display. Its short GIF preview comes from that file. Both are for viewing under the [demonstration media notice](https://github.com/erduo1998-cell/agent-motion/blob/e7c4271a375792da1bfb98005f1edbe9c5c44280/docs/media/LICENSE.md).

The original font notices accompany the files in `reference-library/typography/fonts`. Project diagrams use the project license. For the production footage, source files and applicable terms, see the project notes for [AI 带来的不只是提效](examples/originals/ai-beyond-efficiency/README.md) and [PDSA 循环](examples/originals/pdsa-cycle/README.md). Upstream rights in all materials remain with their owners.

## Studio

Studio uses the Python packages listed in its requirements.txt (NumPy, Pillow, OpenCV headless and fontTools). The installer checks or installs dependencies separately. It uses the creator’s own local fonts and FFmpeg tools. The four subtitle styles in the documentation are a preview from one Mac. The Echo preview is a silent example for viewing. Historical text copies are reading material, not a grant of rights to any third-party content. Check the original source and permissions before reusing any part. The tools described below belong to optional workflows.

## Local matting backend

The original production workflow used RVM MobileNetV3 FP32 through ONNX Runtime on CPU. The installer downloads the same official v1.0.0 ONNX asset; its SHA-256 is pinned in `scripts/rvm-model.json`. The upstream license is also downloaded from a fixed commit and hash-checked. The v1.0.0 code tag and the pinned current code commit contain the same GPL license text; no separate permissive grant for the weight file was found.

The project license does not impose noncommercial terms on RVM, FFmpeg or other upstream software. No upstream RVM implementation files or pretrained weights are bundled. The local adapter invokes the model with its documented ONNX inputs and outputs. Downloading separately does not by itself settle every combined-work licensing question; any later combined binary/model distribution requires its own license review. Source distribution excludes `.runtime/`, `.venv/`, and `node_modules/`.

FFmpeg fallback installation uses only the conda-forge GPL build, through an isolated micromamba prefix. Package-manager and environment licenses remain in the installed packages. The source repository does not redistribute those binary packages. Rejected third-party static builds are not installation defaults.

## Paperstage

三维纸艺底层使用 Shikhar 的 [Papercraft](https://github.com/xikhar/papercraft/tree/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8) 与 [Three.js](https://threejs.org/)。相应版本、改动和 MIT 许可见[随包运行时说明](05-纸艺长镜头/skills/paperstage/runtime/vendor/SOURCES.md)。[三期样片](05-纸艺长镜头/examples/README.md)供观看，技术依赖的许可适用于其各自文件。
