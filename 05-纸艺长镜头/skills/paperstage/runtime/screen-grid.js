import * as THREE from 'three';

// A single display-space pass, shared by stills and the integrated shutter.
// Coordinates belong to the output frame and have no world or time transform.
export function screenGrid(renderer, width, height) {
  const shortSide = Math.min(width, height);
  const material = new THREE.ShaderMaterial({
    uniforms: {
      center: {value:new THREE.Vector2(width/2, height/2)},
      pitch: {value:Math.max(8, shortSide/24)},
      lineWidth: {value:Math.max(.65, shortSide/840)},
    },
    vertexShader: 'void main(){gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader: `
      uniform vec2 center;
      uniform float pitch, lineWidth;
      void main(){
        vec2 dist = abs(mod(gl_FragCoord.xy - center + .5*pitch, pitch) - .5*pitch);
        // Integrate the thin stroke over a pixel so fractional pitches stay quiet.
        vec2 outer = min(dist + .5, vec2(lineWidth*.5));
        vec2 inner = max(dist - .5, vec2(-lineWidth*.5));
        vec2 coverage = max(outer - inner, 0.);
        gl_FragColor = vec4(.13, .14, .13, .054 * max(coverage.x, coverage.y));
      }`,
    transparent:true, depthTest:false, depthWrite:false, toneMapped:false,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2,2),material);
  quad.frustumCulled = false;
  const camera = new THREE.Camera();
  return () => {
    const autoClear = renderer.autoClear;
    try {
      renderer.autoClear = false;
      renderer.render(quad,camera);
    } finally {
      renderer.autoClear = autoClear;
    }
  };
}
