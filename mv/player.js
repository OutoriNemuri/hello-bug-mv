/* player.js — MV 播放器：音频为时钟，逐帧驱动 window.renderFrame(t)。
 * 引擎本身无时钟，渲染可能慢于实时；这里始终渲染“当前音频时间”的最新一帧，丢帧但保持同步。 */
(() => {
  'use strict';
  const TOTAL_FALLBACK = 186.0;
  const $ = s => document.querySelector(s);
  const boot = $('#boot'), bootSub = $('#bootSub'), bootTip = $('#bootTip');
  const start = $('#start'), end = $('#end');
  const hud = $('#hud'), err = $('#err'), errMsg = $('#errMsg'), errCmd = $('#errCmd');
  const statsEl = $('#stats'), statusText = $('#statusText');
  const btnPlay = $('#btnPlay'), icoPlay = $('#icoPlay'), icoPause = $('#icoPause');
  const btnMute = $('#btnMute'), icoVol = $('#icoVol'), icoMuted = $('#icoMuted');
  const btnFs = $('#btnFs'), btnStats = $('#btnStats');
  const seek = $('#seek'), curEl = $('#cur'), durEl = $('#dur'), volEl = $('#vol');
  const buffered = $('#buffered'), audioWarn = $('#audioWarn');
  const canvas = document.getElementById('out');

  const audio = new Audio();
  audio.preload = 'auto';
  audio.crossOrigin = 'anonymous';
  audio.volume = 1;

  const S = {
    t: 0, duration: TOTAL_FALLBACK, playing: false, started: false,
    audioReady: false, audioMissing: false, audioEnded: false,
    lastNow: 0, hideTimer: 0, seeking: false, failed: false,
  };
  let statsOn = false, frames = 0, statT0 = performance.now(), lastRenderMs = 0;
  let busy = false, dirty = true, lastRendered = -1;
  let bootTimer = 0;

  const fmt = s => {
    if (!isFinite(s) || s < 0) s = 0;
    const m = Math.floor(s / 60), q = Math.floor(s % 60);
    return m + ':' + String(q).padStart(2, '0');
  };

  /* ---------------------------------------------------------------- errors */
  function fail(msg, cmd) {
    S.failed = true;
    S.playing = false;
    try { audio.pause(); } catch (e) {}
    boot.classList.add('gone');
    start.classList.add('gone');
    err.hidden = false;
    errMsg.textContent = msg || '未知错误';
    if (cmd) { errCmd.hidden = false; errCmd.textContent = cmd; } else { errCmd.hidden = true; }
  }
  $('#errReload').addEventListener('click', () => location.reload());

  /* file:// 无法 fetch JSON -> 直接给出可执行的启动方式 */
  if (location.protocol === 'file:') {
    fail('浏览器不允许 file:// 页面读取 analysis/*.json，因此这个 MV 需要由一个本地静态服务器打开。\n\n在 mv 目录里执行下面的命令，然后访问 http://127.0.0.1:5173/ ：',
      'node serve.mjs\n\n# 或者（不装 Node 时）\npython -m http.server 8000\n# 然后打开 http://127.0.0.1:8000/');
    return;
  }

  /* ---------------------------------------------------------------- audio */
  function setPlayIcon(playing) {
    icoPlay.hidden = playing;
    icoPause.hidden = !playing;
  }
  function setMuted(m) {
    audio.muted = m;
    icoVol.hidden = m;
    icoMuted.hidden = !m;
  }
  audio.addEventListener('loadedmetadata', () => {
    S.audioReady = true;
    S.audioMissing = false;
    audioWarn.hidden = true;
    drawBuffered();
  });
  audio.addEventListener('error', () => {
    if (!S.audioMissing && !S.audioReady) {
      S.audioMissing = true;
      audioWarn.hidden = false;
      S.audioReady = false;
    }
  });
  audio.addEventListener('ended', () => {
    S.audioEnded = true;
    S.lastNow = performance.now();
  });
  audio.addEventListener('progress', drawBuffered);
  audio.addEventListener('timeupdate', drawBuffered);

  const candidates = () => {
    const rel = [
      'audio/song.wav',
      'audio/final_master.wav',
      '../audio/final_master.wav',
      '../audio/inst_master.wav',
    ];
    return rel.map(p => new URL(p, location.href).href);
  };
  async function pickAudio() {
    for (const url of candidates()) {
      try {
        const r = await fetch(url, { method: 'HEAD', cache: 'no-store' });
        if (r.ok && Number(r.headers.get('content-length') || 1) > 1000) {
          audio.src = url;
          audio.load();
          return url;
        }
      } catch (e) { /* try next */ }
    }
    S.audioMissing = true;
    audioWarn.hidden = false;
    return null;
  }
  pickAudio();

  function drawBuffered() {
    const d = audio.duration;
    if (!d || !isFinite(d) || !audio.buffered.length) { buffered.style.width = '0%'; return; }
    const end = audio.buffered.end(audio.buffered.length - 1);
    buffered.style.width = Math.min(100, (end / S.duration) * 100) + '%';
  }

  /* ---------------------------------------------------------------- playhead */
  function play() {
    if (S.failed) return;
    if (!S.ready) { S.playRequested = true; return; }
    if (S.t >= S.duration - 1e-3) S.t = 0;
    if (!S.started) { S.started = true; start.classList.add('gone'); }
    end.classList.add('gone');
    S.playing = true;
    S.audioEnded = S.t >= (audio.duration || 0) - 1e-3;
    if (!S.audioMissing && S.t < (audio.duration || S.duration)) {
      try { audio.currentTime = S.t; } catch (e) {}
      const p = audio.play();
      if (p && p.catch) p.catch(err => {
        if (err && err.name === 'NotAllowedError') showStatus('浏览器拦截了自动播放，请再次点击播放');
      });
    }
    S.lastNow = performance.now();
    setPlayIcon(true);
    hideHudSoon();
    pump();
  }
  function pause() {
    S.playing = false;
    try { audio.pause(); } catch (e) {}
    setPlayIcon(false);
    clearTimeout(S.hideTimer);
    hud.classList.remove('hide');
    dirty = true;
    pump();
  }
  function toggle() { S.playing ? pause() : play(); }

  function seekTo(t) {
    t = Math.max(0, Math.min(S.duration, t));
    S.t = t;
    S.audioEnded = t >= (audio.duration || 0) - 1e-3;
    if (!S.audioMissing && t < (audio.duration || S.duration)) {
      try { audio.currentTime = t; } catch (e) {}
      if (S.playing) { const p = audio.play(); if (p && p.catch) p.catch(() => {}); }
    } else if (S.playing) {
      try { audio.pause(); } catch (e) {}
    }
    dirty = true;
    renderProgress();
    pump();
  }

  function advance(now) {
    if (!S.playing) return;
    if (!S.audioMissing && !S.audioEnded && !audio.paused && !audio.seeking) {
      const at = audio.currentTime;
      if (at > 0 || S.t === 0) S.t = at;
    } else {
      const dt = Math.max(0, Math.min(0.25, (now - S.lastNow) / 1000));
      S.t += dt;
    }
    S.lastNow = now;
    if (S.t >= S.duration) {
      S.t = S.duration;
      pause();
      end.hidden = false;
      requestAnimationFrame(() => end.classList.remove('gone'));
      hud.classList.add('hide');
    }
  }

  /* ---------------------------------------------------------------- render */
  async function pump() {
    if (busy || !window.renderFrame || S.failed) return;
    if (!dirty && Math.abs(S.t - lastRendered) < 0.0005) return;
    busy = true;
    const t = S.t;
    const t0 = performance.now();
    try {
      await window.renderFrame(t);
      lastRendered = t;
      dirty = false;
      frames++;
    } catch (e) {
      fail('渲染失败：' + (e && e.message ? e.message : e) + '\n\n请尝试刷新；若使用无 GPU 的环境，画面可能无法初始化（需要 WebGL2）。');
    } finally {
      busy = false;
      lastRenderMs = performance.now() - t0;
    }
  }

  function loop(now) {
    requestAnimationFrame(loop);
    if (S.ready) {
      advance(now);
      if (S.playing || dirty) pump();
      renderProgress();
      updateStats(now);
    }
  }
  requestAnimationFrame(loop);

  /* ---------------------------------------------------------------- ui */
  function renderProgress() {
    if (!S.seeking) {
      seek.value = String(Math.round((S.t / S.duration) * 10000));
      curEl.textContent = fmt(S.t);
    }
  }
  function updateStats(now) {
    if (!statsOn) return;
    if (now - statT0 > 500) {
      const fps = (frames * 1000) / (now - statT0);
      statsEl.textContent = Math.round(fps) + ' fps · ' + lastRenderMs.toFixed(0) + ' ms/frame · t=' + S.t.toFixed(2) + 's';
      statT0 = now; frames = 0;
    }
  }
  function showStatus(msg) {
    statusText.textContent = msg;
    clearTimeout(showStatus._t);
    showStatus._t = setTimeout(() => { statusText.textContent = ''; }, 3500);
  }
  function hideHudSoon() {
    hud.classList.remove('hide');
    clearTimeout(S.hideTimer);
    S.hideTimer = setTimeout(() => { if (S.playing) hud.classList.add('hide'); }, 2600);
  }
  function wakeHud() {
    if (!S.playing) return;
    hideHudSoon();
  }

  btnPlay.addEventListener('click', e => { e.stopPropagation(); toggle(); wakeHud(); });
  $('#bigPlay').addEventListener('click', e => { e.stopPropagation(); play(); });
  $('#replay').addEventListener('click', () => { S.t = 0; S.audioEnded = false; end.classList.add('gone'); end.hidden = true; play(); });
  btnMute.addEventListener('click', e => { e.stopPropagation(); setMuted(!audio.muted); });
  btnStats.addEventListener('click', e => {
    e.stopPropagation();
    statsOn = !statsOn;
    statsEl.hidden = !statsOn;
    btnStats.style.opacity = statsOn ? '1' : '';
  });
  btnFs.addEventListener('click', e => { e.stopPropagation(); toggleFs(); });

  function toggleFs() {
    const el = document.documentElement;
    if (document.fullscreenElement) document.exitFullscreen();
    else if (el.requestFullscreen) el.requestFullscreen().catch(() => {});
  }
  document.addEventListener('fullscreenchange', () => { btnFs.style.opacity = document.fullscreenElement ? '1' : ''; });

  seek.addEventListener('input', () => {
    S.seeking = true;
    const t = (Number(seek.value) / 10000) * S.duration;
    curEl.textContent = fmt(t);
  });
  seek.addEventListener('change', () => {
    const t = (Number(seek.value) / 10000) * S.duration;
    S.seeking = false;
    seekTo(t);
    wakeHud();
  });
  seek.addEventListener('pointerdown', () => { S.seeking = true; wakeHud(); });
  seek.addEventListener('pointerup', () => {});
  volEl.addEventListener('input', () => {
    audio.volume = Number(volEl.value) / 100;
    setMuted(audio.volume === 0);
  });

  document.addEventListener('keydown', e => {
    if (e.target && /input|textarea/i.test(e.target.tagName)) return;
    switch (e.key.toLowerCase()) {
      case ' ': case 'k': e.preventDefault(); toggle(); wakeHud(); break;
      case 'arrowright': e.preventDefault(); seekTo(S.t + 5); wakeHud(); break;
      case 'arrowleft': e.preventDefault(); seekTo(S.t - 5); wakeHud(); break;
      case 'l': seekTo(S.t + 10); wakeHud(); break;
      case 'j': seekTo(S.t - 10); wakeHud(); break;
      case 'f': toggleFs(); break;
      case 'm': setMuted(!audio.muted); break;
      case 'd': btnStats.click(); break;
      case 'home': seekTo(0); break;
      case 'end': seekTo(S.duration); break;
    }
  });

  document.addEventListener('mousemove', wakeHud);
  document.addEventListener('touchstart', wakeHud, { passive: true });
  hud.addEventListener('mouseenter', () => { clearTimeout(S.hideTimer); hud.classList.remove('hide'); });

  /* drag & drop a local audio file (fallback) */
  let dragDepth = 0;
  window.addEventListener('dragenter', e => { e.preventDefault(); dragDepth++; document.body.classList.add('dragging'); });
  window.addEventListener('dragover', e => e.preventDefault());
  window.addEventListener('dragleave', e => { e.preventDefault(); if (--dragDepth <= 0) { dragDepth = 0; document.body.classList.remove('dragging'); } });
  window.addEventListener('drop', e => {
    e.preventDefault(); dragDepth = 0; document.body.classList.remove('dragging');
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    if (f.type && !/^audio\//.test(f.type) && !/\.(wav|mp3|ogg|m4a|flac)$/i.test(f.name)) return;
    audio.src = URL.createObjectURL(f);
    audio.load();
    S.audioMissing = false; S.audioReady = false; S.audioEnded = false;
    audioWarn.hidden = true;
    showStatus('已载入本地音频：' + f.name);
  });

  /* ---------------------------------------------------------------- boot */
  const bootStart = performance.now();
  (function bootTick() {
    if (S.ready || S.failed) return;
    const s = Math.floor((performance.now() - bootStart) / 1000);
    bootSub.textContent = s < 8 ? '初始化 WebGL2 与音频分析…'
      : s < 20 ? '预载场景与字体…（' + s + 's）'
      : '仍在准备：字体缺失时首次加载会较慢，请稍候…（' + s + 's）';
    bootTimer = setTimeout(bootTick, 800);
  })();

  (async () => {
    if (!window.ready) throw new Error('引擎没有初始化（window.ready 不存在）');
    const meta = await window.ready;
    S.duration = (meta && Number(meta.duration)) || TOTAL_FALLBACK;
    durEl.textContent = fmt(S.duration);
    S.ready = true;
    clearTimeout(bootTimer);
    boot.classList.add('gone');
    // 先渲染第一帧作为封面
    dirty = true;
    await pump();
    if (!S.started) start.hidden = false;
    if (S.playRequested) { S.playRequested = false; play(); }
    if (S.audioMissing) audioWarn.hidden = false;
    showStatus('MV 已就绪');
  })().catch(e => {
    console.error(e);
    const hint = location.protocol === 'file:'
      ? '\n\n请通过本地服务器打开：在 mv 目录执行 node serve.mjs，然后访问 http://127.0.0.1:5173/'
      : '';
    fail('加载失败：' + (e && e.message ? e.message : e) + hint);
  });

  canvas.addEventListener('webglcontextlost', e => {
    e.preventDefault();
    fail('WebGL 上下文丢失（通常是显卡驱动或显存不足）。\n请刷新页面；也可尝试关闭其他占用 GPU 的窗口。');
  });

  durEl.textContent = fmt(S.duration);
})();
