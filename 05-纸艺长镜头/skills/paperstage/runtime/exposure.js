import * as THREE from 'three';

// The upstream grade pass outputs display sRGB. Decode each shutter sample to
// linear light for summation and encode only the final weighted average.
const vertexShader = 'varying vec2 coord; void main(){coord=uv;gl_Position=vec4(position.xy,0.,1.);}';
const source = 'uniform sampler2D image; varying vec2 coord;';
const decode = 'vec3 decode(vec3 s){return mix(s/12.92,pow((s+.055)/1.055,vec3(2.4)),step(vec3(.04045),s));}';
const encode = 'vec3 encode(vec3 s){return mix(12.92*s,1.055*pow(max(s,0.),vec3(1./2.4))-.055,step(vec3(.0031308),s));}';
function quad(fragment, texture, extra = {}) {
  const material = new THREE.ShaderMaterial({
    uniforms: {image:{value:texture}, weight:{value:1}},
    vertexShader, fragmentShader:source+fragment, depthTest:false, depthWrite:false, ...extra,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2,2), material);
  mesh.frustumCulled = false;
  return mesh;
}

export function exposure(renderer, width, height) {
  const camera = new THREE.OrthographicCamera(-1,1,1,-1,0,1);
  const sample = new THREE.WebGLRenderTarget(width,height,{depthBuffer:false});
  const sum = new THREE.WebGLRenderTarget(width,height,{depthBuffer:false,type:THREE.HalfFloatType});
  const add = quad('uniform float weight;'+decode+'void main(){gl_FragColor=vec4(weight*decode(texture2D(image,coord).rgb),0.);}',sample.texture,{
    transparent:true, blending:THREE.CustomBlending, blendEquation:THREE.AddEquation,
    blendSrc:THREE.OneFactor, blendDst:THREE.OneFactor,
  });
  const present = quad(encode+'void main(){gl_FragColor=vec4(encode(texture2D(image,coord).rgb),1.);}',sum.texture);
  return function integrate(t, fps, count, shutter, frame) {
    if (!(fps > 0 && Number.isInteger(count) && count >= 1 && count <= 32 && shutter >= 0 && shutter <= 1)) {
      throw new Error('Invalid shutter parameters');
    }
    if (count === 1 || shutter === 0) { frame(t,null); return; }
    renderer.setRenderTarget(sum);
    renderer.setClearColor(0,0);
    renderer.clear();
    add.material.uniforms.weight.value = 1 / count;
    for (let i=0; i<count; i++) {
      frame(t+((i+.5)/count-.5)*shutter/fps,sample);
      renderer.setRenderTarget(sum);
      renderer.autoClear = false;
      renderer.render(add,camera);
      renderer.autoClear = true;
    }
    renderer.setRenderTarget(null);
    renderer.render(present,camera);
  };
}
