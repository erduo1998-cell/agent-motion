// Two sparse volumes travel past the lens in world space. Absolute time keeps shutter samples repeatable.
export function atmosphere(S,stations,mode,modern=false,denseDust=false){
  if(modern)return continuousAir(S,stations,mode,denseDust);
  const T=S.THREE;
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=128;
  const ctx=canvas.getContext('2d');
  const gradient=ctx.createRadialGradient(64,64,0,64,64,64);
  gradient.addColorStop(0,'rgba(255,255,255,.94)');
  gradient.addColorStop(.42,'rgba(255,255,255,.52)');
  gradient.addColorStop(1,'rgba(255,255,255,0)');
  ctx.fillStyle=gradient;ctx.fillRect(0,0,128,128);
  const tex=new T.CanvasTexture(canvas), layers=[];
  let seed=491;
  const random=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
  const units=[{x:0,z:5},...stations];
  for(const [i,s] of units.entries()){
    for(const near of [false,true]){
      const group=S.group([s.x,0,s.z+(near?1.65:-2.9)]);
      group.name=mode+'-'+i+(near?'-front':'-rear');
      const count=mode==='mist' ? 6 : near?12:22;
      for(let n=0;n<count;n++){
        const side=n%2?-1:1;
        const x=side*((near?1.35:.6)+random()*3.6);
        const y=.32+random()*(near?1.7:2.8),z=(random()-.5)*1.3;
        const mist=mode==='mist';
        const sprite=new T.Sprite(new T.SpriteMaterial({map:tex,color:mist?0xe6e1da:0xf8eedb,
          opacity:mist?(near?.115:.26):(near?.36:.56),depthWrite:false,depthTest:true,transparent:true}));
        sprite.userData.paperAir=true;
        const size=mist?2.6+random()*2.5:.024+random()*.044;
        sprite.scale.set(size,mist?size*(.25+random()*.25):size,1);
        group.add(sprite);layers.push({sprite,x,y,z,phase:random()*6.283,near,mist});
      }
    }
  }
  return t=>{
    for(const {sprite,x,y,z,phase,near,mist} of layers){
      sprite.position.set(x+(mist?.68:.33)*Math.sin(t*(near?.46:.27)+phase),
        y+(mist?.24:.17)*Math.sin(t*.43+phase*2),z+.15*Math.cos(t*.42+phase));
    }
  };
}

// Give each flight and reading station a continuous strip of suspended matter.
// Two camera-facing instance batches share one absolute clock. No allocations
// or scene graph traversals are needed when a shutter samples the same frame.
function continuousAir(S,stations,mode,denseDust){
  const T=S.THREE, mist=mode==='mist';
  const dust=denseDust && !mist;
  const profile=mist
    ? {spacing:2.7,near:2,far:2,nearOpacity:.12,farOpacity:.23,shade:'#a9a398',light:'#f6eee1'}
    : dust
      ? {spacing:.76,near:35,far:60,nearOpacity:.32,farOpacity:.42,shade:'#74716b',light:'#bdbab2'}
      : {spacing:1.05,near:5,far:8,nearOpacity:.27,farOpacity:.37,shade:'#999790',light:'#c1beb5'};
  const time={value:0};
  let seed=13841;
  const random=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
  const route=[{x:0,z:8.6},...stations];
  const last=route[route.length-1];
  route.push({x:last.x,z:last.z-6});
  const plane=new T.PlaneGeometry(1,1);
  for(const near of [false,true]){
    const centers=[],shape=[];
    // The far layer spans the horizon. The near layer has a quiet opening at
    // eye level; it comes closer along the two sides of the reading face.
    for(let i=1;i<route.length;i++){
      const a=route[i-1],b=route[i];
      const rows=Math.max(1,Math.ceil(Math.abs(b.z-a.z)/profile.spacing));
      const count=near?profile.near:profile.far;
      for(let row=0;row<rows;row++)for(let n=0;n<count;n++){
        const u=(row+random())/rows,side=(row+n)%2?1:-1;
        const lane=a.x+(b.x-a.x)*u;
        const offset=near?1.08+random()*2.12:.28+random()*4.26;
        const z=a.z+(b.z-a.z)*u+(near?2.3:-3.2);
        centers.push(lane+side*offset,.36+random()*(near?2.55:3.65),z);
        const width=mist?(near?2.5:3.4)+random()*2.4:(near?.043:.048)+random()*.082;
        shape.push(width,mist?width*(.22+random()*.22):width*(.62+random()*.44),
          random()*6.283,random());
      }
    }
    const geometry=new T.InstancedBufferGeometry();
    geometry.setIndex(plane.index);
    geometry.setAttribute('position',plane.attributes.position);
    geometry.setAttribute('uv',plane.attributes.uv);
    geometry.setAttribute('center',new T.InstancedBufferAttribute(new Float32Array(centers),3));
    geometry.setAttribute('shape',new T.InstancedBufferAttribute(new Float32Array(shape),4));
    geometry.instanceCount=centers.length/3;
    const material=new T.ShaderMaterial({
      uniforms:{clock:time,rate:{value:near?.49:.32},amount:{value:near?profile.nearOpacity:profile.farOpacity},
        dustLimit:{value:near?.0108:.0068},readingOpacity:{value:near?.13:.48},
        shade:{value:new T.Color(profile.shade)},sun:{value:new T.Color(profile.light)}},
      defines:mist?{MIST:1}:dust?{DENSE_DUST:1}:{},transparent:true,depthWrite:false,depthTest:true,
      vertexShader:`
        attribute vec3 center;
        attribute vec4 shape;
        uniform float clock,rate,dustLimit,readingOpacity;
        varying vec2 local;
        varying float tone, visibility;
        void main(){
          float phase=shape.z;
          vec3 drift=vec3(.53*sin(clock*rate+phase), .23*sin(clock*.41+phase*2.),
            .23*cos(clock*.35+phase));
          vec4 eye=modelViewMatrix*vec4(center+drift,1.);
          vec2 extent=shape.xy;
          #ifdef MIST
          visibility=smoothstep(.35,2.2,-eye.z);
          #else
          float depth=max(.001,-eye.z);
          visibility=smoothstep(.3,1.1,depth);
          // Bound the apparent footprint even as the lens passes a mote.
          // Across a 540px short edge, dust is about 1–2 pixels; a few of the
          // closest pieces approach 3px. Keep the same scale in portrait.
          float lens=max(projectionMatrix[0][0],projectionMatrix[1][1]);
          #ifdef DENSE_DUST
          float diameter=.70+.30*pow(abs(sin(phase)),5.);
          #else
          float diameter=.58+.42*pow(abs(sin(phase)),5.);
          #endif
          float cap=depth*dustLimit*diameter/lens;
          extent*=min(1.,cap/max(extent.x,extent.y));
          vec2 ndc=(projectionMatrix*eye).xy/depth;
          float outside=smoothstep(.70,1.24,length(ndc/vec2(.82,.55)));
          visibility*=mix(readingOpacity,1.,outside);
          #endif
          eye.xy+=position.xy*extent;
          gl_Position=projectionMatrix*eye;
          local=uv*2.-1.;
          tone=shape.w;
        }`,
      fragmentShader:`
        uniform float clock,amount;
        uniform vec3 shade,sun;
        varying vec2 local;
        varying float tone, visibility;
        void main(){
          vec2 p=local;
          #ifdef MIST
          p.y+=.24*sin(p.x*3.+tone*7.+clock*.26)*(1.-abs(p.x));
          float edge=1.-smoothstep(.05,1.,dot(p,p));
          float opacity=edge*edge*amount*(.6+.4*tone);
          #else
          float edge=1.-smoothstep(.06,1.,dot(p,p));
          float opacity=edge*amount*(.74+.26*tone);
          #endif
          opacity*=visibility;
          if(opacity<.006)discard;
          gl_FragColor=vec4(mix(shade,sun,smoothstep(.18,.82,tone)),opacity);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`
    });
    const cloud=new T.Mesh(geometry,material);
    cloud.name=mode+(near?'-front':'-rear');
    cloud.userData.paperAir=true;
    cloud.frustumCulled=false;
    cloud.renderOrder=near?2:1;
    S.scene.add(cloud);
  }
  return t=>{time.value=t;};
}
