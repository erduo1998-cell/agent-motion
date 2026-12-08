# Runtime sources

- `three.module.js` and `three.core.js` come from Three.js 0.187.0. The bundled license is [THREE-LICENSE.txt](./THREE-LICENSE.txt).
- `papercraft/paperkit-2d.js`, `papercraft/paperkit-3d.js` and `papercraft/paper-motion.js` come from [xikhar/papercraft at 30e9aaf](https://github.com/xikhar/papercraft/tree/30e9aaff8aa244e2237f3ea8921952dcd2e8cda8). The bundled license is [papercraft/LICENSE](./papercraft/LICENSE).
- Paperstage adds an optional render target to the upstream post-processing pass for shutter integration and an optional minimum depth sensitivity for low-angle tracking. The original defaults continue to work for direct rendering.
- Continuous-world scenes opt into a screen-space sky gradient for clear-depth pixels. The grade still shades actual paper surfaces in world space.
- Paperstage exposes the existing sheet grain and print tooth controls on the 3D paper stock so that the printed face and physical sheet can share a fine matte surface. Options omitted by existing scenes retain the upstream values.
