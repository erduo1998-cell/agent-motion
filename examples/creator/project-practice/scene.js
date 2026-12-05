// Four drawer bodies keep the proportions and vertical spacing of the production rig.
window.drawScene = function (c,t,config,words) {
  const colors=['#f59e0b','#3b82f6','#10b981','#8b5cf6'];
  const tops=[264,412,560,708], w=940,h=124;
  function ease(x) { x=Math.min(1,Math.max(0,x));return x*x*(3-2*x); }
  function open(i) {
    const span=(i+1<config.beats.length ? config.beats[i+1]:config.duration-.28)-config.beats[i];
    const dt=t-config.beats[i];
    if(dt<0||dt>=span) return 0;
    if(dt<.10) return -.09*Math.sin(dt*Math.PI/.1);
    const rise=ease((dt-.1)/.32);
    return rise*(1-ease((dt-span+.28)/.28));
  }
  function rounded(x,y,width,height,r,color) {
    c.fillStyle=color; c.beginPath(); c.roundRect(x,y,width,height,r); c.fill();
  }
  function label(text,x,y,size,color,align,width) {
    c.textAlign=align;c.fillStyle=color;c.font=size+'px Motion, sans-serif';
    c.fillText(text,x,y,width);
  }
  const bg=c.createRadialGradient(700,490,20,720,500,900);
  bg.addColorStop(0,'#23354b');bg.addColorStop(1,'#0d121e');
  c.fillStyle=bg;c.fillRect(0,0,1440,1080);
  label(words.title,720,153,67,'#eaeff6','center',1220);
  c.strokeStyle='#495767';c.lineWidth=1;c.beginPath();c.moveTo(168,203);c.lineTo(1272,203);c.stroke();
  rounded(213,236,1014,641,31,'#0c1420');
  rounded(226,248,987,615,23,'#293646');
  for(let i=0;i<4;i++) {
    const a=open(i),dx=28*a,dy=-6*Math.max(0,a);
    const x=250+dx,y=tops[i]+dy;
    rounded(245,tops[i]+5,951,126,17,'#0d1622');
    const material=c.createLinearGradient(x,y,x,y+h);
    material.addColorStop(0,'#415164');material.addColorStop(.2,'#344455');material.addColorStop(1,'#1b2735');
    rounded(x,y,w,h,16,material);
    rounded(x+7,y+15,6,h-30,3,colors[i]);
    label(String(i+1).padStart(2,'0'),x+64,y+78,40,colors[i],'center',100);
    label(words.labels[i],x+136,y+79,47,'#f0f4fa','left',410);
    rounded(x+587,y+54,254,16,8,'#202c39');
    const bright=Math.max(0,a);
    if(bright>0){
      c.save(); c.globalAlpha=bright;
      rounded(x+538,y+29,330,67,12,'#16202d');
      label(words.notes[i],x+703,y+74,34,colors[i],'center',295);
      c.restore();
    }
  }
  const duration=config.duration, end=ease((t-duration+.85)/.56);
  for(let i=0;i<4;i++){
    const pulse=Math.max(open(i),end);
    rounded(621+i*56,926,37,5,2,pulse>.05?colors[i]:'#475364');
  }
};
