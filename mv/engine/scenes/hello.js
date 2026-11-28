/* engine/scenes/hello.js -- the procedural scene set for 「ハロー、バグ」 (HELLO, BUG).
 * No image assets: typography, geometry, particles and UI chrome only. ink #0A0B0E / paper #F2EDE3 / signal red #E5322D,
 * cyan #3BE8D0 only from C3. Every draw is a pure function of S.t (seeded noise only).
 */
(() => {
  'use strict';
  const Z = window.Z, D = Z.draw, E = Z.ease;
  const W = 1920, H = 1080;
  const PAL = { void: '#0A0B0E', paper: '#F2EDE3', red: '#E5322D', cyan: '#3BE8D0', grey: '#8B8D93' };
  const HB = () => window.Z.HELLO;
  const font = (ctx, size, fam, w) => (HB() ? HB().font(ctx, size, fam, w) : (ctx.font = w + ' ' + size + 'px sans-serif'));

  // ------------------------------------------------------------------ shared drawing
  function bg(ctx, col) { ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = col; ctx.fillRect(0, 0, W, H); ctx.restore(); }
  function grid(ctx, step, color, a, ox, oy) {
    ctx.save(); ctx.strokeStyle = color; ctx.globalAlpha = a; ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = ((ox || 0) % step); x < W; x += step) { ctx.moveTo(Math.round(x) + 0.5, 0); ctx.lineTo(Math.round(x) + 0.5, H); }
    for (let y = ((oy || 0) % step); y < H; y += step) { ctx.moveTo(0, Math.round(y) + 0.5); ctx.lineTo(W, Math.round(y) + 0.5); }
    ctx.stroke(); ctx.restore();
  }
  function crosshairs(ctx, step, color, a) {
    ctx.save(); ctx.strokeStyle = color; ctx.globalAlpha = a; ctx.lineWidth = 1;
    for (let gx = 0; gx < W; gx += step) for (let gy = 0; gy < H; gy += step) {
      const x = gx + step / 2, y = gy + step / 2;
      ctx.beginPath(); ctx.moveTo(x - 7, y); ctx.lineTo(x + 7, y); ctx.moveTo(x, y - 7); ctx.lineTo(x, y + 7); ctx.stroke();
    }
    ctx.restore();
  }
  function scanlines(ctx, step, color, a, off) {
    ctx.save(); ctx.fillStyle = color; ctx.globalAlpha = a;
    for (let y = (off || 0) % step; y < H; y += step) ctx.fillRect(0, y, W, 1);
    ctx.restore();
  }
  function vignette(ctx, a) {
    const g = ctx.createRadialGradient(W / 2, H / 2, H * 0.25, W / 2, H / 2, H * 0.92);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,' + a + ')');
    ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H); ctx.restore();
  }
  function label(ctx, s, x, y, size, color, a, align, fam) {
    font(ctx, size, fam || 'mono', 400);
    ctx.save(); ctx.globalAlpha = a == null ? 0.6 : a; ctx.fillStyle = color || PAL.paper;
    ctx.textAlign = align || 'left'; ctx.textBaseline = 'middle'; ctx.fillText(s, x, y); ctx.restore();
  }
  function xMark(ctx, x, y, s, th, color, a, rot) {
    ctx.save(); ctx.translate(x, y); if (rot) ctx.rotate(rot);
    ctx.globalAlpha = a; ctx.strokeStyle = color; ctx.lineCap = 'butt'; ctx.lineWidth = th;
    ctx.beginPath(); ctx.moveTo(-s, -s); ctx.lineTo(s, s); ctx.moveTo(s, -s); ctx.lineTo(-s, s); ctx.stroke();
    ctx.restore();
  }
  // deterministic pseudo text rows (interface chrome, never readable content)
  const JUNK = ['0x00', 'null', 'undef', '---', '::', 'ba9', '#F2EDE3', '404', 'ERR', 'OK?', '...', 'HELLO', 'cursor', '0x0F', 'bug', '//'];
  const glyphOf = (i, seed) => JUNK[Math.floor(Z.rnd(i, seed) * JUNK.length) % JUNK.length];
  const KANA = 'アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン0123456789ハローバグ';
  const kanaOf = (i, seed) => KANA[Math.floor(Z.rnd(i, seed) * KANA.length) % KANA.length];

  // ================================================================== 1. title slam
  Z.scene('titleSlam', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt;
      const title = a.title || 'ハロー、バグ', sub = a.sub || 'HELLO, BUG';
      const t0 = a.t0 == null ? 0.35 : a.t0;
      bg(ctx, PAL.void);
      const gk = Z.clamp((lt - 0.1) / 0.9);
      grid(ctx, 120, 'rgba(242,237,227,0.30)', 0.06 * gk, 0, 0);
      crosshairs(ctx, 240, 'rgba(242,237,227,0.35)', 0.10 * gk);
      // slow red scan line rising through the frame
      const sy = H * (1 - Z.fract(lt * 0.16));
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      const g = ctx.createLinearGradient(0, sy - 90, 0, sy + 90);
      g.addColorStop(0, 'rgba(229,50,45,0)'); g.addColorStop(0.5, 'rgba(229,50,45,0.10)'); g.addColorStop(1, 'rgba(229,50,45,0)');
      ctx.fillStyle = g; ctx.fillRect(0, sy - 90, W, 180); ctx.restore();
      // title: one char per ~16th, slamming down
      const chars = [...title];
      const size = a.size || 196;
      font(ctx, size, 'g', 900);
      ctx.save(); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      const sp = size * 0.045;
      const ws = chars.map(c => ctx.measureText(c).width + sp);
      const total = ws.reduce((x, y) => x + y, 0) - sp;
      let cx = W / 2 - total / 2;
      for (let i = 0; i < chars.length; i++) {
        const ct = t0 + i * 0.09, dt = t - ct;
        if (dt >= 0) {
          const k = Z.clamp(dt / 0.22);
          const sc = Z.lerp(2.4, 1, E.outExpo(k));
          ctx.save();
          ctx.translate(cx + ws[i] / 2, H * 0.46 + (1 - k) * -size * 0.1);
          ctx.scale(sc, sc);
          ctx.globalAlpha = 1 - Math.pow(1 - k, 4);
          // red afterimage
          ctx.save(); ctx.globalAlpha *= 0.7 * (1 - k * 0.6); ctx.fillStyle = PAL.red;
          ctx.fillText(chars[i], -size * 0.04 * (1 - k) * 6, size * 0.02 * (1 - k) * 5); ctx.restore();
          ctx.fillStyle = PAL.paper;
          ctx.fillText(chars[i], 0, 0);
          ctx.restore();
        }
        cx += ws[i];
      }
      // red rule under the title
      const rk = Z.clamp((t - (t0 + chars.length * 0.09)) / 0.5);
      if (rk > 0) {
        const rw = (total * 0.98) * E.outExpo(rk);
        ctx.globalAlpha = 0.95; ctx.fillStyle = PAL.red; ctx.fillRect(W / 2 - rw / 2, H * 0.46 + size * 0.62, rw, 4);
      }
      // sub line, letter-spaced mono typed on
      const sk = Z.clamp((t - (t0 + 0.55)) / 0.7);
      if (sk > 0) {
        font(ctx, 26, 'mono', 400);
        ctx.globalAlpha = 0.75 * sk; ctx.fillStyle = PAL.paper; ctx.textAlign = 'center';
        const s2 = sub.split('').join('  ');
        ctx.fillText(s2.slice(0, Math.ceil(s2.length * sk)), W / 2, H * 0.46 + size * 0.92);
      }
      ctx.restore();
      // corner chrome
      label(ctx, 'SEC.00 / INTRO', 44, H - 46, 15, PAL.paper, 0.35 * gk);
      label(ctx, 'NULLP', W - 44, H - 46, 15, PAL.paper, 0.35 * gk, 'right');
      vignette(ctx, 0.5);
      scanlines(ctx, 3, '#000', 0.10, 0);
    },
  });

  // ================================================================== 2. cursor field
  Z.scene('cursorField', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 11;
      const paper = a.mode === 'paper';
      const ink = paper ? PAL.void : PAL.paper;
      bg(ctx, paper ? PAL.paper : PAL.void);
      if (paper) {
        // paper tooth: sparse warm dots
        ctx.save(); ctx.fillStyle = 'rgba(10,11,14,0.035)';
        for (let i = 0; i < 2400; i++) {
          const x = Z.rnd(i, seed) * W, y = Z.rnd(i, seed + 1) * H;
          ctx.fillRect(x, y, 1 + (i % 2), 1);
        }
        ctx.restore();
      }
      grid(ctx, paper ? 160 : 120, paper ? 'rgba(10,11,14,0.30)' : 'rgba(242,237,227,0.30)', paper ? 0.07 : 0.05, lt * 5, 0);
      // drifting interface fragments
      const n = a.n || 16;
      const drift = a.drift == null ? 7 : a.drift;
      for (let i = 0; i < n; i++) {
        const baseX = Z.rnd(i, seed + 2) * W, baseY = 90 + Z.rnd(i, seed + 3) * (H - 180);
        const x = ((baseX + lt * drift * (0.3 + Z.rnd(i, seed + 4))) % (W + 400)) - 200;
        const size = 15 + Math.floor(Z.rnd(i, seed + 5) * 3) * 4;
        const s = a.text && a.text[i] ? a.text[i] : glyphOf(i, seed);
        const appear = Z.clamp((lt - (i * 0.06)) / 0.4);
        if (appear <= 0) continue;
        label(ctx, s, x, baseY, size, ink, (0.20 + 0.18 * Z.rnd(i, seed + 6)) * appear, 'left');
      }
      // carets: one active (red), the rest quietly blinking
      const m = a.carets || 14;
      for (let i = 0; i < m; i++) {
        const cx0 = 120 + Z.rnd(i, seed + 7) * (W - 240), cy0 = 120 + Z.rnd(i, seed + 8) * (H - 240);
        const cx = cx0 + Math.sin(t * 0.35 + i) * 8, cy = cy0 + Math.cos(t * 0.28 + i * 1.7) * 6;
        const h = 16 + Z.rnd(i, seed + 9) * 26;
        const blink = Z.rnd(i, seed + 10) < 0.5 ? (Math.sin(t * (2.2 + Z.rnd(i, seed + 11) * 4) + i) > 0 ? 1 : 0.10) : 1;
        const hot = i === 3;
        ctx.save();
        ctx.globalAlpha = (hot ? 0.95 : 0.32) * blink;
        ctx.fillStyle = hot ? PAL.red : ink;
        ctx.fillRect(cx, cy - h / 2, hot ? 5 : 2.5, h);
        ctx.restore();
        if (hot) {
          ctx.save(); ctx.globalCompositeOperation = 'lighter';
          D.glow(ctx, cx + 2, cy, 110, PAL.red, 0.18 * blink); ctx.restore();
        }
      }
      // a slow sweep: a vertical band of paper light crossing
      const bx = ((lt * 210) % (W + 600)) - 300;
      ctx.save(); ctx.globalCompositeOperation = paper ? 'multiply' : 'lighter';
      const g2 = ctx.createLinearGradient(bx - 160, 0, bx + 160, 0);
      const cc = paper ? '10,11,14' : '242,237,227';
      g2.addColorStop(0, 'rgba(' + cc + ',0)'); g2.addColorStop(0.5, 'rgba(' + cc + ',0.05)'); g2.addColorStop(1, 'rgba(' + cc + ',0)');
      ctx.fillStyle = g2; ctx.fillRect(bx - 160, 0, 320, H); ctx.restore();
      label(ctx, 'CURSOR FIELD / ' + (paper ? 'PAPER' : 'INK'), 44, 44, 14, ink, 0.35);
      scanlines(ctx, 4, paper ? '#0A0B0E' : '#000', paper ? 0.015 : 0.09, 0);
      vignette(ctx, paper ? 0.05 : 0.45);
    },
  });

  // ================================================================== 3. scan band
  Z.scene('scanBand', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 5;
      bg(ctx, '#07080B');
      D.vgrad(ctx, [[0, '#0A0B0E'], [0.6, '#0C0E13'], [1, '#111318']]);
      // skyline: a row of tall thin blocks, cut by the band
      const towers = 26;
      ctx.save();
      for (let i = 0; i < towers; i++) {
        const x = (i / towers) * (W + 120) - 60 + (Z.rnd(i, seed) - 0.5) * 40;
        const h = 120 + Math.pow(Z.rnd(i, seed + 1), 1.4) * 520;
        const w = 26 + Z.rnd(i, seed + 2) * 90;
        ctx.fillStyle = 'rgba(6,7,9,0.95)'; ctx.fillRect(x, H - h, w, h);
        ctx.strokeStyle = 'rgba(242,237,227,0.10)'; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, H - h + 0.5, w, h);
        // tiny window lights
        for (let k = 0; k < 6; k++) {
          if (Z.rnd(i * 9 + k, seed + 3) < 0.45) continue;
          ctx.fillStyle = 'rgba(242,237,227,' + (0.10 + 0.25 * Z.rnd(i * 9 + k, seed + 4)) + ')';
          ctx.fillRect(x + 8 + (k % 2) * (w - 24), H - h + 20 + Math.floor(k / 2) * 34, 7, 9);
        }
      }
      ctx.restore();
      // the band
      const bandSpeed = a.speed || 0.115;
      const by = H * (1.08 - Z.fract(lt * bandSpeed + (a.phase || 0)));
      const bh = a.bandH || 120;
      ctx.save();
      const g = ctx.createLinearGradient(0, by - bh, 0, by + bh);
      g.addColorStop(0, 'rgba(242,237,227,0)');
      g.addColorStop(0.42, 'rgba(242,237,227,0.05)');
      g.addColorStop(0.5, 'rgba(242,237,227,0.16)');
      g.addColorStop(0.58, 'rgba(242,237,227,0.05)');
      g.addColorStop(1, 'rgba(242,237,227,0)');
      ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = g; ctx.fillRect(0, by - bh, W, bh * 2);
      // sharp line at the band centre + a red companion
      ctx.globalAlpha = 0.5; ctx.fillStyle = PAL.paper; ctx.fillRect(0, by, W, 1.5);
      ctx.globalAlpha = 0.35; ctx.fillStyle = PAL.red; ctx.fillRect(0, by + 5, W, 1);
      ctx.restore();
      // a giant glyph revealed only inside the band (clip)
      const gl = a.glyph || 'バグ';
      ctx.save();
      ctx.beginPath(); ctx.rect(0, by - bh * 0.9, W, bh * 1.8); ctx.clip();
      font(ctx, 520, 'g', 900); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.globalAlpha = 0.10; ctx.fillStyle = PAL.paper;
      ctx.fillText(gl, W * 0.72, H * 0.5);
      ctx.globalAlpha = 0.20; ctx.strokeStyle = PAL.paper; ctx.lineWidth = 2; ctx.strokeText(gl, W * 0.72, H * 0.5);
      ctx.restore();
      // horizon glow + dust
      D.vgrad(ctx, [[0.72, 'rgba(229,50,45,0)'], [1, 'rgba(229,50,45,0.16)']], 1, 'lighter');
      D.dust(ctx, t, { n: 40, color: 'rgba(242,237,227,0.30)', seed: seed + 7 });
      scanlines(ctx, 3, '#000', 0.13, 0);
      label(ctx, 'SCANNING / ' + (a.tag || 'SEGMENT'), 44, 44, 14, PAL.paper, 0.32);
      vignette(ctx, 0.6);
    },
  });

  // ================================================================== 4. error cards
  Z.scene('errorCard', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 3;
      bg(ctx, PAL.void);
      grid(ctx, 80, 'rgba(242,237,227,0.30)', 0.04, 0, 0);
      // red wash behind
      D.vgrad(ctx, [[0, 'rgba(229,50,45,0.10)'], [0.55, 'rgba(229,50,45,0)']], 1, 'lighter');
      const n = a.n || 4;
      for (let i = 0; i < n; i++) {
        const tOn = (a.t0 == null ? 0.05 : a.t0) + i * (a.step || 0.55);
        const dt = t - tOn;
        if (dt < 0) continue;
        const k = Z.clamp(dt / 0.18);
        const sc = Z.lerp(1.22, 1, E.outExpo(k));
        const w = 560 + Z.rnd(i, seed) * 300, h = 210 + Z.rnd(i, seed + 1) * 90;
        const x = Z.lerp(W * 0.5 - w / 2, 120 + Z.rnd(i, seed + 2) * (W - 240 - w), Z.clamp(i / Math.max(1, n - 1)));
        const y = 150 + Z.rnd(i, seed + 3) * (H - 300 - h);
        const rot = (Z.rnd(i, seed + 4) - 0.5) * 0.06;
        const beatJit = Math.exp(-Z.fract(t / (Z.clock.spb * 2)) * 5) * 3;
        ctx.save();
        ctx.translate(x + w / 2 + Z.rnds(Math.floor(t * 24), seed + i) * beatJit, y + h / 2);
        ctx.rotate(rot); ctx.scale(sc, sc);
        ctx.globalAlpha = k;
        // body
        ctx.fillStyle = 'rgba(14,15,19,0.94)'; ctx.fillRect(-w / 2, -h / 2, w, h);
        ctx.strokeStyle = 'rgba(242,237,227,0.55)'; ctx.lineWidth = 1.5; ctx.strokeRect(-w / 2 + 0.5, -h / 2 + 0.5, w, h);
        // title bar
        ctx.fillStyle = 'rgba(242,237,227,0.10)'; ctx.fillRect(-w / 2, -h / 2, w, 46);
        ctx.fillStyle = PAL.paper; ctx.globalAlpha = k * 0.9;
        font(ctx, 22, 'g', 700); ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
        ctx.fillText(i % 2 ? 'システム警告' : '重大なエラー', -w / 2 + 20, -h / 2 + 24);
        // close box with red X
        ctx.fillStyle = PAL.red; ctx.fillRect(w / 2 - 46, -h / 2 + 8, 30, 30);
        xMark(ctx, w / 2 - 31, -h / 2 + 23, 8, 2.5, PAL.paper, k, 0);
        // message rows
        ctx.globalAlpha = k * 0.75;
        font(ctx, 26, 'g', 400); ctx.fillStyle = PAL.paper;
        ctx.fillText(i % 3 === 0 ? '応答がありません。' : i % 3 === 1 ? 'この操作は完了できません。' : 'バグを検出しました。', -w / 2 + 24, -h / 2 + 92);
        ctx.globalAlpha = k * 0.35;
        font(ctx, 17, 'mono', 400);
        ctx.fillText('0x' + Math.floor(Z.rnd(i, seed + 5) * 65535).toString(16).toUpperCase().padStart(4, '0') + ' / ' + glyphOf(i, seed + 6), -w / 2 + 24, -h / 2 + 132);
        // progress bar frozen mid-way
        ctx.globalAlpha = k * 0.4; ctx.fillStyle = PAL.paper;
        ctx.fillRect(-w / 2 + 24, h / 2 - 74, w - 48, 2);
        ctx.globalAlpha = k * 0.8; ctx.fillStyle = PAL.red;
        ctx.fillRect(-w / 2 + 24, h / 2 - 74, (w - 48) * (0.15 + 0.7 * Z.rnd(i, seed + 7)), 2);
        ctx.restore();
      }
      scanlines(ctx, 3, '#000', 0.14, 0);
      vignette(ctx, 0.55);
    },
  });

  // ================================================================== 5. red X
  Z.scene('redX', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 9;
      bg(ctx, PAL.void);
      grid(ctx, 140, 'rgba(242,237,227,0.30)', 0.045 * Z.clamp(lt * 1.2), 0, 0);
      const grow = a.grow == null ? 1 : a.grow;
      // giant X behind
      const gk = Z.clamp((lt - (a.delay || 0)) / 1.1);
      const giant = 330 * E.outExpo(gk) * grow;
      if (gk > 0) {
        ctx.save(); ctx.globalCompositeOperation = 'lighter';
        D.glow(ctx, W / 2, H * 0.48, giant * 2.6, PAL.red, 0.16 * gk); ctx.restore();
        ctx.save(); ctx.globalAlpha = 0.14 * gk; xMark(ctx, W / 2, H * 0.48, giant, 44, PAL.red, 1, 0); ctx.restore();
        xMark(ctx, W / 2 + Math.sin(t * 1.1) * 4, H * 0.48 + Math.cos(t * 0.9) * 4, giant, 30 + 6 * Z.clock.pulse(t, 4), PAL.red, 0.92, 0.012 * Math.sin(t * 0.7));
      }
      // secondary X marks closing in
      const n = a.n || 6;
      for (let i = 0; i < n; i++) {
        const tOn = (a.delay || 0) + 0.25 + i * 0.22;
        const dt = t - tOn; if (dt < 0) continue;
        const k = Z.clamp(dt / 0.9);
        const ang = Z.rnd(i, seed) * Z.TAU, dist = Z.lerp(1100, 380 + Z.rnd(i, seed + 1) * 420, E.outExpo(k));
        const x = W / 2 + Math.cos(ang) * dist * 1.25, y = H * 0.5 + Math.sin(ang) * dist * 0.8;
        const s = (26 + Z.rnd(i, seed + 2) * 60) * Z.lerp(0.4, 1, k);
        xMark(ctx, x, y, s, 8 + 10 * k, PAL.red, 0.85 * k, (Z.rnd(i, seed + 3) - 0.5) * 0.5);
      }
      // hairlines quadrisecting the frame (targeting reticle)
      ctx.save(); ctx.globalAlpha = 0.18 * Z.clamp(lt * 0.8); ctx.strokeStyle = PAL.paper; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(W / 2, 0); ctx.lineTo(W / 2, H * 0.48 - giant); ctx.moveTo(W / 2, H * 0.48 + giant); ctx.lineTo(W / 2, H);
      ctx.moveTo(0, H * 0.48); ctx.lineTo(W / 2 - giant, H * 0.48); ctx.moveTo(W / 2 + giant, H * 0.48); ctx.lineTo(W, H * 0.48); ctx.stroke(); ctx.restore();
      label(ctx, 'TARGET LOST', W - 44, 44, 14, PAL.red, 0.7, 'right');
      label(ctx, 'X ' + String(Math.floor(lt * 3) + 1).padStart(3, '0'), 44, 44, 14, PAL.paper, 0.35);
      vignette(ctx, 0.62);
      scanlines(ctx, 3, '#000', 0.10, 0);
    },
  });

  // ================================================================== 6. grid break
  Z.scene('gridBreak', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 21;
      bg(ctx, PAL.void);
      const cols = a.cols || 12, rows = a.rows || 7;
      const cw = W / cols, chh = H / rows;
      const p = Z.clamp((lt - (a.delay || 0)) / (a.dur || 1.6));
      const ep = E.outExpo(p);
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      D.glow(ctx, W / 2, H / 2, 900 * (0.3 + ep), PAL.red, 0.13 * p);
      ctx.restore();
      for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
        const idx = j * cols + i;
        const cx = (i + 0.5) * cw, cy = (j + 0.5) * chh;
        const dx = cx - W / 2, dy = cy - H / 2;
        const r = Math.sqrt(dx * dx + dy * dy) / Math.sqrt(W * W + H * H) * 2;
        const local = Z.clamp((p - r * 0.35) / 0.65);
        if (local <= 0) continue;
        const el = E.outCubic(local);
        const off = 1200 * el * (0.4 + Z.rnd(idx, seed) * 1.2);
        const rot = (Z.rnd(idx, seed + 1) - 0.5) * 2.2 * el;
        const sc = Z.lerp(1, 0.35 + Z.rnd(idx, seed + 2) * 0.9, el);
        ctx.save();
        ctx.translate(cx + (dx / (Math.abs(dx) + Math.abs(dy) + 1e-3)) * off, cy + (dy / (Math.abs(dx) + Math.abs(dy) + 1e-3)) * off);
        ctx.rotate(rot); ctx.scale(sc, sc);
        ctx.globalAlpha = (1 - el * 0.85) * (0.28 + 0.5 * Z.rnd(idx, seed + 3));
        ctx.fillStyle = idx % 7 === 0 ? 'rgba(229,50,45,0.55)' : 'rgba(242,237,227,0.10)';
        ctx.fillRect(-cw / 2 + 2, -chh / 2 + 2, cw - 4, chh - 4);
        ctx.globalAlpha = (1 - el) * 0.65;
        ctx.strokeStyle = idx % 5 === 0 ? PAL.red : 'rgba(242,237,227,0.5)';
        ctx.lineWidth = idx % 5 === 0 ? 2 : 1;
        ctx.strokeRect(-cw / 2 + 2.5, -chh / 2 + 2.5, cw - 5, chh - 5);
        ctx.restore();
      }
      // shatter cracks from the centre
      const lines = D.crackNet(a.crackSeed || 77, W / 2, H / 2, 26, 1300);
      D.cracks(ctx, lines, E.outExpo(Z.clamp(p * 1.3)), { glow: PAL.red, core: '#FFD9D6', alpha: 0.55 * (1 - p * 0.4), width: 1.2 });
      // shake streaks
      if (p > 0.02 && p < 0.9) {
        const sy = Z.rnds(Math.floor(t * 24), seed + 4);
        ctx.save(); ctx.globalAlpha = 0.10 * (1 - p); ctx.fillStyle = PAL.paper;
        for (let i = 0; i < 18; i++) ctx.fillRect(0, Math.abs(Z.rnds(i + Math.floor(t * 24), seed + 5)) * H, W, 1);
        ctx.restore();
      }
      vignette(ctx, 0.5);
      scanlines(ctx, 3, '#000', 0.12, 0);
    },
  });

  // ================================================================== 7. ring radar
  Z.scene('ringRadar', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 31;
      const cy = a.cy == null ? H * 0.5 : H * a.cy, cx = a.cx == null ? W * 0.5 : W * a.cx;
      bg(ctx, PAL.void);
      grid(ctx, 96, 'rgba(242,237,227,0.30)', 0.05, 0, 0);
      const col = a.color || PAL.paper, acc = a.accent || PAL.red;
      const grow = a.grow == null ? 1 : a.grow;
      const p = Z.clamp((lt - (a.delay || 0)) / (a.dur || 5));
      // rings
      const rings = a.rings || 5;
      for (let i = 0; i < rings; i++) {
        const k = Z.clamp(p * 1.4 - i * 0.12);
        if (k <= 0) continue;
        const r = (170 + i * 150) * E.outCubic(k) * grow * (1 + 0.02 * Z.clock.pulse(t, 4));
        ctx.save();
        ctx.globalAlpha = (0.55 - i * 0.07) * k;
        ctx.strokeStyle = i === 0 ? acc : col; ctx.lineWidth = i === 0 ? 2.5 : 1.2;
        ctx.beginPath(); ctx.arc(cx, cy, r, 0, Z.TAU); ctx.stroke();
        // tick marks
        ctx.globalAlpha *= 0.7;
        for (let m = 0; m < 48; m++) {
          const ang = (m / 48) * Z.TAU;
          const l = m % 4 === 0 ? 12 : 5;
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(ang) * (r - l), cy + Math.sin(ang) * (r - l));
          ctx.lineTo(cx + Math.cos(ang) * r, cy + Math.sin(ang) * r);
          ctx.stroke();
        }
        ctx.restore();
      }
      // radar sweep
      const ang = t * 0.85;
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      const rr = 170 + rings * 150;
      const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, rr);
      g.addColorStop(0, Z.rgba(acc, 0.16)); g.addColorStop(1, Z.rgba(acc, 0));
      ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, rr, ang - 0.9, ang); ctx.closePath(); ctx.fill();
      ctx.globalAlpha = 0.5; ctx.strokeStyle = acc; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(ang) * rr, cy + Math.sin(ang) * rr); ctx.stroke();
      ctx.restore();
      // orbiting X marks — the bug being tracked
      const orb = a.orbit == null ? 4 : a.orbit;
      for (let i = 0; i < orb; i++) {
        const k = Z.clamp(p * 1.6 - 0.2 - i * 0.1); if (k <= 0) continue;
        const oa = ang * (0.6 + Z.rnd(i, seed) * 0.7) + (i / orb) * Z.TAU;
        const orad = (240 + Z.rnd(i, seed + 1) * (rings - 1) * 150) * grow * E.outCubic(k);
        const x = cx + Math.cos(oa) * orad, y = cy + Math.sin(oa) * orad * 0.92;
        const s = 16 + Z.rnd(i, seed + 2) * 26;
        ctx.save(); ctx.globalCompositeOperation = 'lighter'; D.glow(ctx, x, y, s * 5, acc, 0.22 * k); ctx.restore();
        xMark(ctx, x, y, s, 4 + 4 * k, acc, 0.9 * k, oa * 0.5);
      }
      // core
      const pk = 1 + 0.35 * Z.clock.pulse(t, 4);
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      D.glow(ctx, cx, cy, 130 * pk, col, 0.35); ctx.restore();
      D.disc(ctx, cx, cy, 5 * pk, col, 0.9);
      label(ctx, 'RADAR / LOCK ' + String(Math.min(99, Math.floor(p * 100))).padStart(2, '0') + '%', 44, 44, 14, col, 0.35);
      vignette(ctx, 0.55);
      scanlines(ctx, 3, '#000', 0.10, 0);
    },
  });

  // ================================================================== 8. glyph rain
  Z.scene('glyphRain', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 41;
      const col = a.color || PAL.paper, acc = a.accent || PAL.red;
      bg(ctx, PAL.void);
      if (a.wash) D.vgrad(ctx, [[0, Z.rgba(a.wash, 0.22)], [1, 'rgba(10,11,14,0)']], 1, 'lighter');
      const cols = a.cols || 34, cw = W / cols;
      font(ctx, a.size || 24, 'mono', 400);
      ctx.save(); ctx.textAlign = 'center'; ctx.textBaseline = 'top';
      for (let i = 0; i < cols; i++) {
        const speed = 120 + Z.rnd(i, seed) * 320;
        const off = Z.rnd(i, seed + 1) * (H + 600);
        const len = 8 + Math.floor(Z.rnd(i, seed + 2) * 16);
        const x = (i + 0.5) * cw + (Z.rnd(i, seed + 3) - 0.5) * 6;
        const head = ((lt * speed + off) % (H + 700)) - 350;
        for (let k = 0; k < len; k++) {
          const y = head - k * (a.step || 30);
          if (y < -40 || y > H + 40) continue;
          const f = 1 - k / len;
          const ch = kanaOf(i * 31 + k + Math.floor((lt * 2) + i), seed + 9);
          ctx.globalAlpha = (a.alpha == null ? 1 : a.alpha) * (k === 0 ? 0.95 : 0.10 + 0.5 * f * f);
          ctx.fillStyle = k === 0 ? acc : col;
          ctx.fillText(ch, x, y);
        }
      }
      ctx.restore();
      // horizontal glitch bars
      const nb = a.bars == null ? 6 : a.bars;
      for (let i = 0; i < nb; i++) {
        const q = Math.floor(t * 12);
        const y = Z.rnds(q * 3 + i, seed + 4) * 0.5 * H + H * 0.25;
        const h = 6 + Math.abs(Z.rnds(q + i, seed + 5)) * 40;
        const dx = Z.rnds(q * 7 + i, seed + 6) * 40;
        ctx.save(); ctx.globalAlpha = 0.10; ctx.fillStyle = i % 3 === 0 ? acc : col;
        ctx.fillRect(dx, y, W, h); ctx.restore();
      }
      scanlines(ctx, 3, '#000', 0.16, 0);
      vignette(ctx, 0.62);
    },
  });

  // ================================================================== 9. white out
  Z.scene('whiteOut', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt, seed = a.seed || 51;
      const p = Z.clamp((lt - (a.delay || 0)) / (a.dur || 2.2));
      const cyan = a.cyan == null ? 1 : a.cyan;
      bg(ctx, PAL.void);
      // ink field dissolving
      ctx.save(); ctx.globalAlpha = (1 - p) * 0.7;
      grid(ctx, 120, 'rgba(242,237,227,0.30)', 0.05, 0, 0);
      ctx.restore();
      // white disc blooms from the centre
      const R = E.outExpo(p) * 1900;
      ctx.save();
      const g = ctx.createRadialGradient(W / 2, H * 0.5, Math.max(1, R * 0.62), W / 2, H * 0.5, Math.max(2, R));
      g.addColorStop(0, 'rgba(242,237,227,1)');
      g.addColorStop(0.75, 'rgba(242,237,227,0.96)');
      g.addColorStop(1, 'rgba(242,237,227,0)');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      ctx.restore();
      // cyan rim
      if (cyan > 0) {
        ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = cyan * (0.55 - p * 0.3);
        ctx.strokeStyle = PAL.cyan; ctx.lineWidth = 12;
        ctx.beginPath(); ctx.arc(W / 2, H * 0.5, Math.max(1, R * 0.9), 0, Z.TAU); ctx.stroke(); ctx.restore();
        D.glow(ctx, W / 2, H * 0.5, R * 0.7, PAL.cyan, 0.10 * cyan * (1 - p));
      }
      // specks blown outward
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 90; i++) {
        const ang = Z.rnd(i, seed) * Z.TAU, d = (0.2 + Z.rnd(i, seed + 1)) * 1400 * E.outCubic(Z.clamp(p * 1.2 - Z.rnd(i, seed + 2) * 0.3));
        const x = W / 2 + Math.cos(ang) * d, y = H * 0.5 + Math.sin(ang) * d * 0.7;
        ctx.globalAlpha = 0.5 * (1 - p) * Z.rnd(i, seed + 3);
        ctx.fillStyle = i % 9 === 0 ? PAL.cyan : PAL.paper;
        const s = 1 + Z.rnd(i, seed + 4) * 4; ctx.fillRect(x, y, s, s);
      }
      ctx.restore();
      label(ctx, 'WHITEOUT', 44, 44, 14, PAL.void, 0.35 * (1 - p) + 0.2);
      scanlines(ctx, 3, '#0A0B0E', 0.04 * (1 - p), 0);
    },
  });

  // ================================================================== 10. credits
  Z.scene('credits', {
    draw(ctx, S) {
      const a = S.args, t = S.t, lt = S.lt;
      bg(ctx, PAL.void);
      grid(ctx, 160, 'rgba(242,237,227,0.30)', 0.035 * Z.clamp(lt * 0.8), 0, 0);
      const lines = a.lines || [];
      ctx.save(); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      let y = a.y0 == null ? 300 : a.y0;
      for (let i = 0; i < lines.length; i++) {
        const L = lines[i];
        const tOn = (a.t0 || 0.3) + (L.delay == null ? i * 0.16 : L.delay);
        const k = Z.clamp((t - tOn) / 0.45);
        const size = L.size || 34;
        if (k > 0) {
          ctx.save();
          ctx.globalAlpha = k * (L.a == null ? 1 : L.a);
          font(ctx, size, L.fam || 'g', L.weight || 400);
          ctx.fillStyle = L.color || PAL.paper;
          const yy = y + (1 - E.outCubic(k)) * 14;
          if (L.spacing) {
            const s2 = [...L.text].join(' '.repeat(Math.max(0, L.spacing - 1)));
            ctx.fillText(s2, W / 2, yy);
          } else ctx.fillText(L.text, W / 2, yy);
          if (L.rule) {
            ctx.globalAlpha = k * 0.7; ctx.fillStyle = PAL.red;
            ctx.fillRect(W / 2 - L.rule / 2, yy + size * 0.85, L.rule * k, 2);
          }
          ctx.restore();
        }
        y += (L.gap == null ? size * 1.9 : L.gap);
      }
      ctx.restore();
      const fk = Z.clamp((t - (a.footT || 2.2)) / 0.8);
      label(ctx, a.foot || '', 44, H - 46, 13, PAL.paper, 0.30 * fk);
      label(ctx, 'NULLP / 2026', W - 44, H - 46, 13, PAL.paper, 0.30 * fk, 'right');
      vignette(ctx, 0.55);
      scanlines(ctx, 3, '#000', 0.10, 0);
    },
  });
})();
