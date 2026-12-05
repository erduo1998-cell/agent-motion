(() => {
  const canvas = document.querySelector('#stage');
  const ctx = canvas.getContext('2d', { alpha: false });
  const config = window.motionContent;
  const select = document.querySelector('#variant');
  const slider = document.querySelector('#time');
  const play = document.querySelector('#play');
  let time = 0, start = null, frame;
  const ready = document.fonts.load('32px Motion').catch(() => []);
  function renderAt(seconds) {
    time = Math.max(0, Math.min(config.duration, seconds));
    ctx.save();
    ctx.setTransform(canvas.width / 1440, 0, 0, canvas.height / 1080, 0, 0);
    window.drawScene(ctx, time, config, config[select.value]);
    ctx.restore();
    slider.value = time;
  }
  function pause() { cancelAnimationFrame(frame); start = null; play.textContent = '播放'; }
  function tick(now) {
    renderAt((now - start) / 1000);
    if (time < config.duration) frame = requestAnimationFrame(tick); else pause();
  }
  play.onclick = () => {
    if (start !== null) { pause(); return; }
    if (time >= config.duration) time = 0;
    start = performance.now() - time * 1000; play.textContent = '暂停';
    frame = requestAnimationFrame(tick);
  };
  slider.max = config.duration;
  slider.oninput = () => { pause(); renderAt(Number(slider.value)); };
  select.onchange = () => renderAt(time);
  window.film = { ready, duration: config.duration, renderAt, setVariant(name) {
    if (!['original', 'replacement'].includes(name)) throw new Error('Unknown content variant');
    select.value = name; renderAt(time);
  } };
  ready.then(() => renderAt(0));
})();
