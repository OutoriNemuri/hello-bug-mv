/* engine/timeline.js -- THE EDIT for 「ハロー、バグ」 (HELLO, BUG) by NullP.
 *
 * 168 BPM / 4/4 / 128 bars / 182.857 s. Bars are read from analysis/audio.json (bars[].index is 1-based).
 * Lyrics come from engine/lyrics_timing.js (mv/tools/gen_lyrics_timing.py <- score/melody.json + lyrics/lyrics_ja.txt):
 * the JIZURA layer is off in this film -- every line is drawn by engine/hello_text.js so the karaoke is exact.
 * 33 shots, 11 sections, ~26 visual ideas (see mv/STORYBOARD.md).
 */
(() => {
  'use strict';
  const Z = window.Z, D = Z.draw, E = Z.ease;
  const W = 1920, H = 1080;

  Z.TITLE = 'ハロー、バグ';
  Z.TITLE_SUB = 'HELLO, BUG';
  Z.ARTIST = 'NullP';
  Z.CREDIT = 'Music / Lyrics / Movie：NullP';

  const PAL = { void: '#0A0B0E', paper: '#F2EDE3', red: '#E5322D', cyan: '#3BE8D0' };

  Z.setup = async audio => {
    const B = n => { const b = audio.bars.find(x => x.index === n); return b ? b.start : (n - 1) * 1.4285714285714; };
    const END = 182.857143;
    const TOTAL = 186.0;                                    // + 3.1 s of end card
    const HB = () => Z.HELLO;

    // ---------------------------------------------------------------- sections + their grade
    const LOOKS = ['void', 'ink', 'warn', 'red', 'glitch', 'scan', 'black', 'red', 'black', 'cyan', 'void'];
    const secs = audio.sections.map((s, i) => Object.assign({}, s, { look: LOOKS[i] || 'void' }));
    Z.SECTIONS = secs;
    Z.sectionAt = t => { for (let i = 0; i < secs.length; i++) if (t >= secs[i].start && t < secs[i].end) return secs[i]; return secs[secs.length - 1]; };

    Z.LOOKS = {
      void: { boil: 0.9, bloom: 0.45, bloomThreshold: 0.58, grain: 0.055, vignette: 0.45, ca: 0.3, lutA: 'mono', lutMix: 0.05 },
      ink: { boil: 0.7, bloom: 0.30, bloomThreshold: 0.72, grain: 0.05, vignette: 0.22, ca: 0.25, lutA: 'mono', lutMix: 0.03 },
      scan: { boil: 0.8, bloom: 0.40, bloomThreshold: 0.62, grain: 0.055, vignette: 0.5, ca: 0.35, lutA: 'mono', lutMix: 0.05 },
      warn: { boil: 1.0, bloom: 0.50, bloomThreshold: 0.55, grain: 0.065, vignette: 0.5, ca: 0.7, beatCA: 0.9, lutA: 'mono', lutMix: 0.05 },
      red: { boil: 1.1, bloom: 0.72, bloomThreshold: 0.50, grain: 0.07, vignette: 0.42, ca: 1.1, beatCA: 1.5, beatBloom: 0.3, lutA: 'mono', lutMix: 0.05 },
      glitch: { boil: 1.2, glitch: 0.30, bloom: 0.45, bloomThreshold: 0.55, grain: 0.085, vignette: 0.5, ca: 1.8, lutA: 'mono', lutMix: 0.05 },
      black: { boil: 0.6, bloom: 0.28, bloomThreshold: 0.75, grain: 0.05, vignette: 0.62, ca: 0.0, lutA: 'mono', lutMix: 0.02 },
      cyan: { boil: 1.0, bloom: 0.85, bloomThreshold: 0.46, grain: 0.06, vignette: 0.30, ca: 0.9, beatCA: 1.2, beatBloom: 0.25, exposure: 0.10, lutA: 'mono', lutMix: 0.04 },
    };
    Z.LOOK_DEFAULT = Z.LOOKS.void;

    // ---------------------------------------------------------------- lyric typography helpers
    // one karaoke line (the current line of the song), drawn on the text layer
    const LYC = o => (ctx, S) => {
      const L = HB().lineAt(S.t, o.lead == null ? 0.30 : o.lead, o.tail == null ? 0.75 : o.tail);
      if (L) HB().drawKaraoke(ctx, L, S.t, o);
    };
    // chorus: the hook phrase slams in per character, the rest of the line karaokes underneath
    const HOOK = o => (ctx, S) => {
      const h = HB(), L = h.lineAt(S.t, o.lead == null ? 0.24 : o.lead, o.tail == null ? 0.55 : o.tail);
      if (!L) return;
      const ct = h.charTimes(L), parts = L.parts || [L.text];
      const col = o.color || PAL.paper;
      const st = { size: o.size || 150, y: o.y || H * 0.42, color: col, accent: o.accent || PAL.red, glow: o.glow, weight: 900 };
      if (parts.length > 1) {
        h.drawSlamText(ctx, S.t, parts[0], ct.slice(0, parts[0].length), st);
        const off = parts[0].length + 1, tail = parts[1];
        h.drawKaraokeText(ctx, S.t, tail, ct.slice(off, off + tail.length), {
          y: o.tailY || H * 0.685, size: o.tailSize || 44, color: col, accent: o.accent || PAL.red, dim: 0.34,
        });
      } else h.drawSlamText(ctx, S.t, L.text, ct, st);
    };
    const STACK = o => (ctx, S) => { HB().drawStack(ctx, S.t, o); };
    const TERM = o => (ctx, S) => { const L = HB().lineAt(S.t, 0.3, 0.6); if (L) HB().drawTerminal(ctx, S.t, L, o); };

    // ---------------------------------------------------------------- shots
    const S = [];
    const shot = (id, t0, t1, scene, args, extra) => { if (t1 > t0 + 1e-3) S.push(Object.assign({ id, t0, t1, scene, args }, extra || {})); };

    // ===== INTRO 1-8 (0.000-11.429): black -> title slam -> the scan starts
    shot('s01', 0, B(3), 'cursorField', { mode: 'ink', carets: 7, n: 6, drift: 4, seed: 4 },
      { lyric: 'none', hud: false, trans: { type: 'black', dur: 0.6 }, post: { bloom: 0.3, vignette: 0.7 } });

    shot('s02', B(3), B(6), 'titleSlam', { title: Z.TITLE, sub: Z.TITLE_SUB, t0: 0.22, size: 200 },
      { lyric: 'none', hud: false, trans: { type: 'flash', dur: 0.10, color: '#F2EDE3' }, post: { grain: 0.05, vignette: 0.55, bloom: 0.4 } });

    shot('s03', B(6), B(9), 'scanBand', { speed: 0.10, glyph: 'バグ', tag: 'INTRO', seed: 5 },
      { lyric: 'none', trans: { type: 'slices', dur: 0.25 }, text: LYC({ y: H * 0.74, size: 58, color: PAL.paper, accent: PAL.red, lead: 0.1 }) });

    // ===== A1 9-24 (11.429-34.286): paper-white page, cursors, sparse type
    shot('s04', B(9), B(13), 'cursorField', { mode: 'paper', n: 14, carets: 11, drift: 9, seed: 12 },
      { lyric: 'none', hudInk: true, trans: { type: 'flash', dur: 0.28, color: '#F2EDE3' }, post: { bloom: 0.0, bloomThreshold: 1.0, vignette: 0.04, ca: 0.15, grain: 0.03, lutMix: 0, contrast: 1.0 },
        text: LYC({ y: H * 0.72, size: 58, color: PAL.void, accent: PAL.red }) });

    shot('s05', B(13), B(17), 'cursorField', { mode: 'ink', n: 18, carets: 13, drift: 7, seed: 13 },
      { lyric: 'none', trans: { type: 'ink', dur: 0.45 }, text: LYC({ y: H * 0.72, size: 58, color: PAL.paper, accent: PAL.red }) });

    shot('s06', B(17), B(21), 'scanBand', { speed: 0.075, glyph: 'ノイズ', tag: 'A-MELO', seed: 9, phase: 0.35 },
      { lyric: 'none', trans: { type: 'xfade', dur: 0.5 }, text: LYC({ y: H * 0.73, size: 56, color: PAL.paper, accent: PAL.red }) });

    shot('s07', B(21), B(25), 'cursorField', { mode: 'ink', n: 20, carets: 9, drift: 11, seed: 21 },
      { lyric: 'none', trans: { type: 'slices', dur: 0.2 }, post: { ca: 0.6, beatCA: 0.8, vignette: 0.5 },
        text: LYC({ y: H * 0.72, size: 58, color: PAL.paper, accent: PAL.red }) });

    // ===== B1 25-32 (34.286-45.714): the red X approaches
    shot('s08', B(25), B(29), 'redX', { grow: 0.55, n: 5, delay: 0.05, seed: 9 },
      { lyric: 'none', trans: { type: 'flash', dur: 0.14, color: '#E5322D' },
        text: LYC({ y: H * 0.75, size: 54, color: PAL.paper, accent: PAL.red, lead: 0.2 }) });

    shot('s09', B(29), B(33), 'redX', { grow: 1.05, n: 8, delay: 0.0, seed: 19 },
      { lyric: 'none', trans: { type: 'slices', dur: 0.2 }, post: { glitch: 0.14, ca: 1.6, beatCA: 1.6 },
        text: LYC({ y: H * 0.76, size: 54, color: PAL.paper, accent: PAL.red }) });

    // ===== C1 33-48 (45.714-68.571): the grid breaks, the hook goes full frame
    shot('s10', B(33), B(37), 'gridBreak', { cols: 12, rows: 7, delay: 0.0, dur: 1.7, seed: 21 },
      { lyric: 'none', trans: { type: 'flash', dur: 0.12, color: '#F2EDE3' }, post: { bloom: 0.8, bloomThreshold: 0.48, beatCA: 2.2, beatBloom: 0.35 },
        text: HOOK({ size: 156, y: H * 0.40 }) });

    shot('s11', B(37), B(41), 'gridBreak', { cols: 9, rows: 6, delay: 0.0, dur: 1.3, seed: 27, crackSeed: 91 },
      { lyric: 'none', trans: { type: 'shatter', dur: 0.3 }, text: HOOK({ size: 152, y: H * 0.44 }) });

    shot('s12', B(41), B(45), 'redX', { grow: 1.25, n: 10, delay: 0.0, seed: 33 },
      { lyric: 'none', trans: { type: 'wipe', dur: 0.22 }, post: { ca: 2.0, beatCA: 2.4, glitch: 0.10 },
        text: HOOK({ size: 150, y: H * 0.40 }) });

    shot('s13', B(45), B(49), 'glyphRain', { cols: 36, seed: 41, color: PAL.paper, accent: PAL.red, size: 24, bars: 8 },
      { lyric: 'none', trans: { type: 'zoom', dur: 0.3 }, post: { bloom: 0.75, bloomThreshold: 0.5 },
        text: HOOK({ size: 146, y: H * 0.38, tailY: H * 0.70 }) });

    // ===== INTERLUDE 49-56 (68.571-80.0): error cards, glitch montage, glyph rain
    shot('s14', B(49), B(52), 'errorCard', { n: 4, seed: 3, step: 0.5 },
      { lyric: 'none', hud: false, trans: { type: 'flash', dur: 0.10, color: '#E5322D' }, post: { glitch: 0.22, ca: 1.4 } });

    shot('s15', B(52), B(54.5), 'errorCard', { n: 6, seed: 8, step: 0.30 },
      { lyric: 'none', hud: false, trans: { type: 'slices', dur: 0.12 }, post: { glitch: 0.45, ca: 2.6, grain: 0.10 } });

    shot('s16', B(54.5), B(57), 'glyphRain', { cols: 44, seed: 47, color: PAL.paper, accent: PAL.red, size: 26, bars: 12, alpha: 0.9 },
      { lyric: 'none', hud: false, trans: { type: 'ink', dur: 0.2 }, post: { glitch: 0.35, ca: 2.0, bloom: 0.6 } });

    // ===== A2 57-72 (80.0-102.857): scan bands, the lonely half of the song
    shot('s17', B(57), B(61), 'scanBand', { speed: 0.06, glyph: '欠落', tag: 'A-MELO 2', seed: 15, phase: 0.15, bandH: 150 },
      { lyric: 'none', trans: { type: 'xfade', dur: 0.5 },
        text: LYC({ y: H * 0.74, size: 56, color: PAL.paper, accent: PAL.red }) });

    shot('s18', B(61), B(65), 'scanBand', { speed: 0.045, glyph: '修復', tag: 'A-MELO 2', seed: 23, phase: 0.55, bandH: 170 },
      { lyric: 'none', trans: { type: 'xfade', dur: 0.5 }, post: { bloom: 0.35, exposure: -0.05 },
        text: LYC({ y: H * 0.74, size: 56, color: PAL.paper, accent: PAL.red }) });

    shot('s19', B(65), B(69), 'cursorField', { mode: 'ink', n: 12, carets: 6, drift: 3, seed: 31 },
      { lyric: 'none', trans: { type: 'ink', dur: 0.5 }, post: { vignette: 0.6, bloom: 0.3 },
        text: LYC({ y: H * 0.73, size: 56, color: PAL.paper, accent: PAL.red }) });

    shot('s20', B(69), B(73), 'scanBand', { speed: 0.035, glyph: '境界', tag: 'A-MELO 2', seed: 35, phase: 0.8, bandH: 200 },
      { lyric: 'none', trans: { type: 'xfade', dur: 0.5 }, post: { bloom: 0.32, vignette: 0.66 },
        text: LYC({ y: H * 0.74, size: 56, color: PAL.paper, accent: PAL.red }) });

    // ===== B2 73-80 (102.857-114.286): half-time, text only, one line at a time
    shot('s21', B(73), B(77), 'solid', { color: PAL.void },
      { lyric: 'none', trans: { type: 'black', dur: 0.6 }, post: { bloom: 0.2, grain: 0.05, vignette: 0.7, ca: 0 },
        text: STACK({ x: W / 2, yTop: H * 0.42, lh: 132, size: 54, from: 0, to: 3 }) });

    shot('s22', B(77), B(81), 'solid', { color: PAL.void },
      { lyric: 'none', trans: { type: 'black', dur: 0.4 }, post: { bloom: 0.22, vignette: 0.7, ca: 0 },
        text: STACK({ x: W / 2, yTop: H * 0.42, lh: 132, size: 54, from: 0, to: 3 }) });

    // ===== C2 81-96 (114.286-137.143): rings, the bug becomes a star ring
    shot('s23', B(81), B(85), 'ringRadar', { rings: 5, grow: 0.75, orbit: 4, seed: 31, dur: 4.5 },
      { lyric: 'none', trans: { type: 'flash', dur: 0.14, color: '#F2EDE3' }, post: { beatCA: 2.0, beatBloom: 0.35 },
        text: HOOK({ size: 148, y: H * 0.42 }) });

    shot('s24', B(85), B(89), 'ringRadar', { rings: 6, grow: 1.0, orbit: 7, seed: 37, dur: 5 },
      { lyric: 'none', trans: { type: 'iris', dur: 0.3, cx: W / 2, cy: H / 2, color: '#E5322D' },
        text: HOOK({ size: 150, y: H * 0.42 }) });

    shot('s25', B(89), B(93), 'ringRadar', { rings: 7, grow: 1.1, orbit: 9, seed: 43, dur: 5, accent: PAL.red },
      { lyric: 'none', trans: { type: 'slices', dur: 0.2 }, post: { ca: 1.8, beatCA: 2.2, bloom: 0.85 },
        text: HOOK({ size: 152, y: H * 0.40 }) });

    shot('s26', B(93), B(97), 'redX', { grow: 1.35, n: 12, delay: 0.0, seed: 53 },
      { lyric: 'none', trans: { type: 'flash', dur: 0.10, color: '#E5322D' }, post: { glitch: 0.12, ca: 2.2 },
        text: HOOK({ size: 152, y: H * 0.40 }) });

    // ===== BRIDGE 97-104 (137.143-148.571): black, one line, almost still
    shot('s27', B(97), B(105), 'solid', { color: '#08090B' },
      { lyric: 'none', hud: false, trans: { type: 'black', dur: 0.8 }, post: { boil: 0.3, bloom: 0.18, grain: 0.045, vignette: 0.75, ca: 0 },
        text: LYC({ y: H * 0.52, size: 76, color: PAL.paper, accent: PAL.red, lead: 0.4, tail: 0.9, dim: 0.16 }) });

    // ===== C3 105-120 (148.571-171.429): white out, cyan enters, everything is light
    shot('s28', B(105), B(109), 'whiteOut', { delay: 0.0, dur: 2.0, cyan: 1, seed: 51 },
      { lyric: 'none', hudInk: true, trans: { type: 'flash', dur: 0.30, color: '#F2EDE3' }, post: { bloom: 0.10, bloomThreshold: 0.99, exposure: 0.0, vignette: 0.10 },
        text: HOOK({ size: 150, y: H * 0.40, color: PAL.void, accent: PAL.red }) });

    shot('s29', B(109), B(113), 'ringRadar', { rings: 6, grow: 1.0, orbit: 6, seed: 61, dur: 4, color: PAL.cyan, accent: PAL.cyan },
      { lyric: 'none', trans: { type: 'flash', dur: 0.16, color: '#3BE8D0' }, post: { bloom: 0.9, bloomThreshold: 0.44, exposure: 0.1 },
        text: HOOK({ size: 150, y: H * 0.40 }) });

    shot('s30', B(113), B(117), 'glyphRain', { cols: 40, seed: 67, color: PAL.paper, accent: PAL.cyan, size: 25, bars: 5, wash: PAL.cyan },
      { lyric: 'none', trans: { type: 'slices', dur: 0.18 }, post: { bloom: 0.95, bloomThreshold: 0.44, exposure: 0.12 },
        text: HOOK({ size: 152, y: H * 0.38 }) });

    shot('s31', B(117), B(121), 'whiteOut', { delay: 0.0, dur: 3.2, cyan: 0.7, seed: 71 },
      { lyric: 'none', hudInk: true, trans: { type: 'wipe', dur: 0.2 }, post: { bloom: 0.12, bloomThreshold: 0.99, exposure: 0.02, vignette: 0.10 },
        text: HOOK({ size: 148, y: H * 0.42, color: PAL.void, accent: PAL.red }) });

    // ===== OUTRO 121-128 (171.429-182.857 + tail): everything shuts down, one last line, credits
    shot('s32', B(121), 179.0, 'cursorField', { mode: 'ink', n: 5, carets: 4, drift: 2, seed: 77 },
      { lyric: 'none', hud: false, trans: { type: 'black', dur: 0.9 }, post: { vignette: 0.72, bloom: 0.3, ca: 0.2 },
        text: LYC({ y: H * 0.70, size: 62, color: PAL.paper, accent: PAL.red, lead: 0.4, tail: 1.0 }) });

    shot('s33', 179.0, TOTAL, 'credits', {
      t0: 0.35, y0: 246, foot: 'ハロー、バグ / HELLO, BUG', footT: 2.6,
      lines: [
        { text: Z.TITLE, size: 92, fam: 'g', weight: 900, gap: 66 },
        { text: Z.TITLE_SUB, size: 24, fam: 'mono', spacing: 2, gap: 96, a: 0.7 },
        { text: 'Music / Lyrics / Movie：NullP', size: 26, gap: 62, a: 0.85 },
        { text: '歌：重音テト（VOCALOID）', size: 26, gap: 54, a: 0.85 },
        { text: '声庫「重音テト OU用日本語統合ライブラリー」', size: 21, gap: 46, a: 0.6 },
        { text: '© 小山乃舞世 2008', size: 21, gap: 74, a: 0.6 },
        { text: '本作品は非商用の同人作品です', size: 20, gap: 40, a: 0.5 },
        { text: 'ハロー、バグ', size: 34, fam: 'g', weight: 700, gap: 60, rule: 88, a: 0.95 },
      ],
    }, { lyric: 'none', hud: false, trans: { type: 'black', dur: 1.2 }, post: { boil: 0.8, bloom: 0.35, vignette: 0.55, ca: 0 } });

    Z.SHOTS = S;
    window.__zankoMeta.duration = TOTAL;
    Z.MV = { total: TOTAL, shots: S.length };

    // ---------------------------------------------------------------- HUD (tiny corner chrome)
    const SEC_NAME = { intro: 'INTRO', verse: 'A-MELO', 'pre-chorus': 'B-MELO', chorus: 'CHORUS', interlude: 'ERROR', bridge: 'BRIDGE', outro: 'OUTRO' };
    Z.hud = (ctx, St) => {
      const t = St.t;
      const fade = Z.clamp((t - 1.2) / 0.8) * Z.clamp((179.0 - t) / 1.0);
      if (fade <= 0) return;
      const sec = Z.sectionAt(t);
      const bar = Math.max(1, Math.floor(t / (Z.clock.spb * 4)) + 1);
      const f = Math.floor(t * 30);
      const tc = [Math.floor(t / 60), Math.floor(t) % 60, f % 30].map(n => String(n).padStart(2, '0')).join(':');
      // on paper-white sections the chrome has to flip to ink or it disappears
      const ink = !!(St.shot && St.shot.hudInk) || !!(St.args && St.args.mode === 'paper');
      const C = ink ? PAL.void : PAL.paper;
      ctx.save();
      ctx.globalAlpha = (ink ? 0.55 : 0.42) * fade; ctx.fillStyle = C; ctx.strokeStyle = C; ctx.lineWidth = 1;
      ctx.textBaseline = 'top'; ctx.textAlign = 'left';
      HB().font(ctx, 15, 'mono', 400);
      ctx.fillText(Z.TITLE + ' / ' + Z.TITLE_SUB, 44, 34);
      ctx.beginPath(); ctx.moveTo(44, 58); ctx.lineTo(44 + 120 + 24 * St.clock.pulse(t, 6), 58); ctx.stroke();
      if (sec) ctx.fillText(SEC_NAME[sec.label] || String(sec.label).toUpperCase(), 44, 66);
      ctx.textAlign = 'right';
      ctx.fillText(tc, W - 44, 34);
      ctx.fillText('BAR ' + String(bar).padStart(3, '0') + ' / 128', W - 44, 54);
      ctx.textAlign = 'left';
      ctx.fillText('168 BPM', 44, H - 40);
      ctx.globalAlpha = 0.30 * fade;
      ctx.fillRect(44, H - 24, (W - 88) * Z.clamp(t / END), 1);
      ctx.restore();
    };
    Z.globalFX = (P, t) => {
      // a hair of flash on each section downbeat keeps cuts breathing
      const sec = Z.sectionAt(t);
      const dt = t - sec.start;
      if (dt >= 0 && dt < 0.10) P.flash = Math.max(P.flash || 0, 0.10 * (1 - dt / 0.10));
    };
  };
})();
