/* engine/hello_text.js -- lyric typography for 「ハロー、バグ」.
 * The JIZURA layer is disabled in this film (lyric: 'none' everywhere): all lyrics are drawn here from
 * engine/lyrics_timing.js, which mv/tools/gen_lyrics_timing.py generates from score/melody.json (per-note truth).
 * Everything is a pure function of t.
 */
(() => {
  'use strict';
  const Z = window.Z;
  const W = 1920, H = 1080;

  const HB = (window.Z.HELLO = {});
  HB.PAL = { void: '#0A0B0E', paper: '#F2EDE3', red: '#E5322D', cyan: '#3BE8D0', grey: '#8B8D93', dim: '#4A4C52' };
  // system Japanese faces only (no downloaded TTFs): gothic = Yu Gothic / Meiryo / BIZ UDGothic / MS Gothic
  HB.F = {
    g: '"Yu Gothic","YuGothic","Meiryo","BIZ UDGothic","MS Gothic",sans-serif',
    m: '"Yu Mincho","YuMincho","MS PMincho","MS Mincho",serif',
    mono: '"Consolas","MS Gothic",monospace',
  };
  const TIM = () => window.LYRICS_TIMING || { lines: [], tokens: [] };
  HB.timing = TIM;

  HB.font = (ctx, size, fam, weight) => {
    const f = typeof fam === 'string' && fam.length < 3 ? (HB.F[fam] || fam) : (fam || HB.F.g);
    ctx.font = (weight || 700) + ' ' + size + 'px ' + f;
  };

  // ---- line lookup ---------------------------------------------------------------------------------------------
  HB.lines = () => TIM().lines || [];
  HB.lineAt = (t, lead, tail) => {
    const L = HB.lines(); const a = lead == null ? 0.3 : lead, b = tail == null ? 0.7 : tail;
    for (let i = 0; i < L.length; i++) { const l = L[i]; if (t >= l.start - a && t <= l.end + b) return l; }
    return null;
  };
  HB.lineIndexAt = t => { const L = HB.lines(); for (let i = 0; i < L.length; i++) if (t < L[i].start) return i; return L.length - 1; };

  // per display character time (kanji text vs mora tokens: map char index -> token start proportionally)
  HB.charTimes = L => {
    const ch = [...L.text], n = L.notes.length;
    if (!L.__ct) {
      const ct = [];
      for (let i = 0; i < ch.length; i++) {
        const pos = ch.length === 1 ? 0 : (i / (ch.length - 1)) * (n - 1);
        const k = Math.min(n - 1, Math.floor(pos)), f = pos - k;
        const s0 = L.notes[k].s, s1 = L.notes[Math.min(n - 1, k + 1)].s;
        ct.push(k + 1 < n ? s0 + (s1 - s0) * f : s0);
      }
      L.__ct = ct;
    }
    return L.__ct;
  };

  // ---------------------------------------------------------------------------------------------- one line, karaoke
  // o: { x, y, size, fam, weight, color, accent, alpha, spacing, align, cursor, rule, glow, dim }
  HB.drawKaraoke = (ctx, L, t, o) => {
    if (!L) return null;
    return HB.drawKaraokeText(ctx, t, L.text, HB.charTimes(L), Object.assign({ end: L.end, start: L.start }, o));
  };
  // explicit text + times (sub-phrases of a line); o.start/o.end drive the progress hairline
  HB.drawKaraokeText = (ctx, t, text, ct, o) => {
    const size = o.size || 64, ch = [...text];
    HB.font(ctx, size, o.fam || 'g', o.weight || 700);
    const sp = (o.spacing == null ? 0.06 : o.spacing) * size;
    const ws = ch.map(c => ctx.measureText(c).width + sp);
    const total = ws.reduce((a, b) => a + b, 0) - sp;
    const x0 = o.align === 'left' ? (o.x || 0) : o.align === 'right' ? (o.x || W) - total : (o.x == null ? W / 2 : o.x) - total / 2;
    const y = o.y == null ? H * 0.78 : o.y;
    const base = o.color || HB.PAL.paper, acc = o.accent || HB.PAL.red;
    const alpha = o.alpha == null ? 1 : o.alpha;
    ctx.save();
    ctx.textBaseline = 'middle'; ctx.textAlign = 'center';
    // unsung body
    ctx.globalAlpha = alpha * (o.dim == null ? 0.26 : o.dim);
    ctx.fillStyle = base;
    let cx = x0;
    for (let i = 0; i < ch.length; i++) { ctx.fillText(ch[i], cx + ws[i] / 2, y); cx += ws[i]; }
    // sung portion, per character clip
    let last = -1;
    cx = x0;
    for (let i = 0; i < ch.length; i++) {
      const tStart = ct[i], tEnd = i + 1 < ch.length ? ct[i + 1] : (o.end == null ? ct[i] + 0.3 : o.end);
      if (t >= tStart) {
        const p = tEnd > tStart ? Z.clamp((t - tStart) / (tEnd - tStart)) : 1;
        last = i;
        ctx.save();
        ctx.beginPath(); ctx.rect(cx - 2, y - size, (ws[i] + 4) * p, size * 2); ctx.clip();
        ctx.globalAlpha = alpha;
        if (o.glow) { ctx.shadowColor = o.glow; ctx.shadowBlur = o.glowR || size * 0.5; }
        ctx.fillStyle = acc && o.hot !== false ? acc : base;
        ctx.fillText(ch[i], cx + ws[i] / 2, y);
        ctx.restore();
      }
      cx += ws[i];
    }
    // caret after the last sung char
    if (o.cursor !== false && last >= 0) {
      let cw = 0; for (let i = 0; i <= last; i++) cw += ws[i];
      const blink = 0.55 + 0.45 * Math.sin(t * 9.5);
      ctx.globalAlpha = alpha * blink; ctx.fillStyle = acc;
      ctx.fillRect(x0 + cw - sp * 0.4, y - size * 0.52, Math.max(2, size * 0.075), size * 1.04);
    }
    // hairline rule: fills with the line
    if (o.rule !== false) {
      const s0 = o.start == null ? ct[0] : o.start, e0 = o.end == null ? ct[ct.length - 1] : o.end;
      const p = Z.clamp((t - s0) / Math.max(0.2, e0 - s0));
      ctx.globalAlpha = alpha * 0.5; ctx.fillStyle = base;
      ctx.fillRect(x0, y + size * 0.78, total, 1.5);
      ctx.globalAlpha = alpha; ctx.fillStyle = acc;
      ctx.fillRect(x0, y + size * 0.78, total * p, 1.5);
    }
    ctx.restore();
    return { x0, x1: x0 + total, total, y };
  };

  // ------------------------------------------------------------------------------------- stacked lines (B2 / bridge)
  // o: { x, yTop, lh, size, fam, from, to, current: index, color, accent, showAll }
  HB.drawStack = (ctx, t, o) => {
    const L = HB.lines(); const size = o.size || 46, lh = o.lh || size * 1.75;
    const cur = HB.lineAt(t, 0.4, 0.5);
    for (let i = 0; i < L.length; i++) {
      if (o.from != null && i < o.from) continue;
      if (o.to != null && i > o.to) continue;
      const l = L[i];
      const y = (o.yTop || H * 0.3) + (i - (o.from || 0)) * lh;
      const active = cur && cur.i === l.i;
      const past = t > l.end + 0.5;
      if (!active && !past && !o.showAll) continue;
      const a = active ? 1 : past ? 0.22 : 0.5;
      HB.drawKaraoke(ctx, l, t, {
        x: o.x, y, size: active ? size : size * 0.86, fam: o.fam, weight: o.weight,
        color: o.color, accent: o.accent, alpha: a, dim: 0.34, cursor: active, rule: active,
      });
    }
  };

  // --------------------------------------------------------------------------- chorus wall: each char slams on its note
  // o: { y, size, fam, color, accent, x, jitter }
  HB.drawSlam = (ctx, t, L, o) => {
    if (!L) return null;
    return HB.drawSlamText(ctx, t, o.hook && L.parts ? L.parts[0] : L.text, HB.charTimes(L), o);
  };
  // explicit text + per-char times (the chorus hook is the first phrase of the line: its times are the head of charTimes)
  HB.drawSlamText = (ctx, t, text, ct, o) => {
    const size = o.size || 120, ch = [...text];
    HB.font(ctx, size, o.fam || 'g', o.weight || 900);
    const sp = (o.spacing == null ? 0.04 : o.spacing) * size;
    const ws = ch.map(c => ctx.measureText(c).width + sp);
    const total = ws.reduce((a, b) => a + b, 0) - sp;
    const x0 = (o.x == null ? W / 2 : o.x) - total / 2;
    const y = o.y == null ? H * 0.5 : o.y;
    ctx.save(); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    let cx = x0;
    for (let i = 0; i < ch.length; i++) {
      const dt = t - ct[i];
      if (dt < 0) { cx += ws[i]; continue; }
      const k = Z.clamp(dt / 0.24);
      const sc = Z.lerp(1.9, 1, Z.ease.outExpo(k));
      const a = 1 - Math.pow(1 - k, 3);
      const jx = Z.rnds(i + Math.floor(ct[i] * 10), (o.seed || 3)) * (o.jitter == null ? 6 : o.jitter) * (1 - k);
      ctx.save();
      ctx.translate(cx + ws[i] / 2 + jx, y + (1 - k) * size * 0.22);
      ctx.rotate((1 - k) * (i % 2 ? 0.05 : -0.05));
      ctx.scale(sc, sc);
      ctx.globalAlpha = a * (o.alpha == null ? 1 : o.alpha);
      // red ghost offset
      if (dt < 0.4) { ctx.save(); ctx.globalAlpha = a * 0.55 * (1 - dt / 0.4); ctx.fillStyle = o.accent || HB.PAL.red; ctx.fillText(ch[i], -size * 0.03 * (1 - k) * 8, 0); ctx.restore(); }
      if (o.glow) { ctx.shadowColor = o.glow; ctx.shadowBlur = o.glowR || size * 0.4; }
      ctx.fillStyle = o.color || HB.PAL.paper;
      ctx.fillText(ch[i], 0, 0);
      ctx.restore();
      cx += ws[i];
    }
    ctx.restore();
    return { x0, x1: x0 + total, total };
  };

  // ----------------------------------------------------------------------------------------------- terminal writer
  // o: { x, y, size, color, accent, label }
  HB.drawTerminal = (ctx, t, L, o) => {
    if (!L) return;
    const size = o.size || 40;
    HB.font(ctx, size, 'mono', 400);
    const ch = [...L.text], ct = HB.charTimes(L);
    let shown = 0;
    for (let i = 0; i < ch.length; i++) if (t >= ct[i]) shown = i + 1;
    const str = ch.slice(0, shown).join('');
    ctx.save(); ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
    if (o.label) {
      HB.font(ctx, size * 0.52, 'mono', 400);
      ctx.globalAlpha = (o.alpha == null ? 1 : o.alpha) * 0.55; ctx.fillStyle = o.accent || HB.PAL.red;
      ctx.fillText(o.label, o.x, o.y - size * 1.15);
    }
    HB.font(ctx, size, 'mono', 400);
    ctx.globalAlpha = o.alpha == null ? 1 : o.alpha;
    ctx.fillStyle = o.color || HB.PAL.paper;
    ctx.fillText(str, o.x, o.y);
    const w = ctx.measureText(str).width;
    if (Math.sin(t * 9) > -0.2) { ctx.fillStyle = o.accent || HB.PAL.red; ctx.fillRect(o.x + w + size * 0.18, o.y - size * 0.52, size * 0.42, size * 1.02); }
    ctx.restore();
  };
})();
