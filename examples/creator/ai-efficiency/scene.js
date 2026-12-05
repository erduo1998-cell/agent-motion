// All positions are in the editable 1440 × 1080 design space.
window.drawScene = function (c, t, config, words) {
  const [enter, pile, pass, approve] = config.beats;
  const progress = (start, length) => {
    const x = Math.max(0, Math.min(1, (t - start) / length));
    return x * x * (3 - 2 * x);
  };
  function line(x, y, endX, endY, color, weight = 3) {
    c.beginPath(); c.strokeStyle=color; c.lineWidth=weight;
    c.moveTo(x,y); c.lineTo(endX,endY); c.stroke();
  }
  function label(text, x, y, size, color, width) {
    c.fillStyle=color; c.font=size+'px Motion, sans-serif'; c.textAlign='center';
    c.fillText(text,x,y,width);
  }
  function sheet(x, y, scale, checked) {
    c.save(); c.translate(x, y); c.scale(scale,scale);
    c.fillStyle='rgba(50,40,28,.1)'; c.fillRect(7,9,144,164);
    c.fillStyle='#fbfaf4'; c.fillRect(0,0,144,164);
    c.strokeStyle='#a99e8a'; c.lineWidth=1.8; c.strokeRect(0,0,144,164);
    c.fillStyle='#7b705e'; c.fillRect(21,27,64,7);
    c.fillStyle='#b8b09e'; [100,84,101,67].forEach((w,i)=>c.fillRect(21,59+16*i,w,3));
    if(checked>0){
      c.save(); c.globalAlpha*=checked; c.lineCap='round';
      line(79,123,93,138,words.accent,6);
      line(93,138,119,106,words.accent,6); c.restore();
    }
    c.restore();
  }
  c.fillStyle='#eee9db'; c.fillRect(0,0,1440,1080);
  for(let i=0;i<75;i++) { const y=(i*137)%1080,x=(i*353)%1440;
    line(x,y,x+19+i%17,y+1,'rgba(75,63,40,.055)',1); }
  label(words.title,720,204,79,'#292622',1190);
  line(117,262,1323,262,'#aa9a7c',2);
  c.save();
  const zoom=1+.027*progress(enter,config.duration);
  c.translate(720-19*progress(pass,.8),540);c.scale(zoom,zoom);c.translate(-720,-540);
  sheet(337,409-12*progress(enter,.75),1.25,0);
  [0,.27,.57].forEach((delay,i)=>{
    const a=progress(pile+delay,.41);
    c.save(); c.globalAlpha=a;
    sheet(357+28*i+37*a,399-8*i,1.11,0); c.restore();
  });
  const a=progress(pass,1.11),tip=606+254*a;
  line(606,488,tip,488,words.accent,4);
  if(a>0){c.save();c.globalAlpha=Math.min(1,a*7);line(tip-14,478,tip,488,words.accent,4);line(tip,488,tip-14,498,words.accent,4);c.restore();}
  sheet(935,404-11*progress(approve,.42),1.25,progress(approve,.42));
  label(words.left,457,691,57,'#39352d',392);label(words.right,1023,691,57,'#39352d',392);
  line(942,724,942+165*progress(approve,.6),724,words.accent,9);
  c.restore(); label(words.label,720,906,37,'#665d50',1000);
};
