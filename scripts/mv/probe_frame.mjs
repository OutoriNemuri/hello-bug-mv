#!/usr/bin/env node
/**
 * probe_frame.mjs — headless-Edge + WebGL2 frame probe / capture for the MV engine.
 * Serves the project over a tiny static server, drives Edge via Playwright, renders frames with
 * window.renderFrame(t), pulls pixels with gl.readPixels (fast path, no canvas.toDataURL) and streams
 * raw RGBA into a single ffmpeg process -> PNG sequence and/or mp4.
 *
 *   node scripts/mv/probe_frame.mjs --frames 30 --out render/probe --mp4 render/probe/out.mp4
 *   node scripts/mv/probe_frame.mjs --frames 1 --times 5 --out render/probe
 *   options: --url engine/index.html --start 4 --fps 30 --w 1280 --h 720
 *            --angle default|swiftshader|d3d11|nogpu --timeout 600000
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';

// cross-platform ffmpeg: env override > @ffmpeg-installer (win32-x64 / linux-x64 / darwin-*) > PATH
const cjsRequire = createRequire(import.meta.url);
function ffmpegBin() {
  try { return cjsRequire('@ffmpeg-installer/ffmpeg').path; } catch (e) { return 'ffmpeg'; }
}
// msedge on Windows, bundled playwright chromium elsewhere (GitHub Actions / Linux)
const BROWSER_CHANNEL = process.env.DSH_BROWSER_CHANNEL || (process.platform === 'win32' ? 'msedge' : null);

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJ = path.resolve(__dirname, '..', '..');      // vocaloid-song/
const ROOT = path.join(PROJ, 'mv');                    // project root (engine/, analysis/, ...)

const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf('--' + k); return i < 0 ? d : (argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : true); };
const OUT = path.resolve(PROJ, String(arg('out', 'render/probe')));
const MP4 = arg('mp4', null);
const FRAMES = Number(arg('frames', 1));
const START = Number(arg('start', 4));
const FPS = Number(arg('fps', 30));
const URLPATH = String(arg('url', 'engine/index.html'));
const ANGLE = String(arg('angle', 'nogpu'));
const W = Number(arg('w', 0)), H = Number(arg('h', 0));
const TIMES = arg('times', null);
const TIMEOUT = Number(arg('timeout', 900000));
const NOPOST = !!arg('nopost', false);
const NO_PNG = !!arg('no-png', false);            // skip PNG sequence (disk-saver: mp4 only)
const CRF = String(arg('crf', '18'));
const PRESET = String(arg('preset', 'veryfast'));
const FFMPEG = String(arg('ffmpeg', process.env.FFMPEG || ffmpegBin()));

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf', '.lrc': 'text/plain; charset=utf-8', '.svg': 'image/svg+xml',
  '.webp': 'image/webp', '.mp3': 'audio/mpeg', '.wav': 'audio/wav' };

const server = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  let p = decodeURIComponent(u.pathname);
  if (p === '/') p = '/engine/index.html';
  const f = path.join(ROOT, p);
  if (!f.startsWith(ROOT)) { res.writeHead(403).end(); return; }
  fs.readFile(f, (err, buf) => {
    if (err) { res.writeHead(404, { 'content-type': 'text/plain' }).end('404 ' + p); return; }
    if (f.endsWith('.html') && u.searchParams.get('w')) {
      buf = Buffer.from(String(buf).replace(/width="\d+" height="\d+"/,
        'width="' + u.searchParams.get('w') + '" height="' + u.searchParams.get('h') + '"'));
    }
    res.writeHead(200, { 'content-type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', 'cache-control': 'no-store' }).end(buf);
  });
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const PORT = server.address().port;

const pw = await import(pathToFileURL(path.join(ROOT, 'node_modules', 'playwright', 'index.js')).href);
const chromium = pw.chromium || (pw.default && pw.default.chromium);
const angleArgs = {
  default: ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  nogpu: ['--disable-gpu', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  swiftshader: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--use-gl=angle'],
  d3d11: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'],
}[ANGLE] || [];

const browser = await chromium.launch({
  ...(BROWSER_CHANNEL ? { channel: BROWSER_CHANNEL } : {}),
  headless: true,
  args: [...angleArgs, '--mute-audio', '--disable-renderer-backgrounding', '--force-color-profile=srgb'],
});
const ctx = await browser.newContext({ viewport: { width: W || 1280, height: H || 720 }, deviceScaleFactor: 1 });
const page = await ctx.newPage();
page.setDefaultTimeout(TIMEOUT);
let glErrors = 0;
page.on('pageerror', e => console.log('  pageerror', String(e.message).slice(0, 200)));
page.on('console', m => { const s = m.text(); if (m.type() === 'error' && !/404|Failed to load resource/.test(s)) console.log('  page', s.slice(0, 200)); });

let url = 'http://127.0.0.1:' + PORT + '/' + URLPATH;
if (W && H) url += (url.includes('?') ? '&' : '?') + 'w=' + W + '&h=' + H;
console.log('[probe] ' + url + '  angle=' + ANGLE);
await page.goto(url, { waitUntil: 'domcontentloaded', timeout: TIMEOUT });

const glinfo = await page.evaluate(() => {
  const c = document.createElement('canvas'); c.width = 16; c.height = 16;
  const g = c.getContext('webgl2'); const out = { webgl2: !!g };
  if (g) {
    const dbg = g.getExtension('WEBGL_debug_renderer_info');
    out.renderer = dbg ? g.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : g.getParameter(g.RENDERER);
    out.version = g.getParameter(g.VERSION);
    out.maxTex = g.getParameter(g.MAX_TEXTURE_SIZE);
    out.colorBufferFloat = !!g.getExtension('EXT_color_buffer_float');
    out.colorBufferHalfFloat = !!g.getExtension('EXT_color_buffer_half_float');
    out.ext = g.getSupportedExtensions().length;
  }
  return out;
});
console.log('[probe] WebGL2=' + glinfo.webgl2 + ' | ' + glinfo.renderer + ' | ext=' + glinfo.ext +
  ' | halfFloatRT=' + glinfo.colorBufferHalfFloat + ' floatRT=' + glinfo.colorBufferFloat);

const tReady = Date.now();
const meta = await page.evaluate(async () => {
  const t = Date.now(); const st = {};
  try { Object.assign(st, await window.ready || {}); } catch (e) { st.err = String(e && e.message); }
  st.waitMs = Date.now() - t;
  const c = document.getElementById('out'); st.canvas = [c.width, c.height];
  const g = c.getContext('webgl2'); st.contextLost = !!g && g.isContextLost();
  return st;
}).catch(e => ({ err: String(e) }));
console.log('[probe] ready ' + (Date.now() - tReady) + ' ms ' + JSON.stringify(meta) + (meta.contextLost ? '  *** CONTEXT LOST ***' : ''));

if (NOPOST) {
  const ok = await page.evaluate(() => { const Z = window.Z; if (!Z || !Z.post) return false; Z.post.render = () => {}; return true; });
  console.log('[probe] nopost ' + ok);
}

fs.mkdirSync(OUT, { recursive: true });
const times = TIMES ? String(TIMES).split(',').map(Number) : Array.from({ length: FRAMES }, (_, i) => +(START + i / FPS).toFixed(5));
const [CW, CH] = meta.canvas || [1920, 1080];

// one ffmpeg process: raw rgba (bottom-up from readPixels) -> PNG sequence and/or mp4
const mkFF = (args) => {
  const p = spawn(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba',
    '-s', CW + 'x' + CH, '-r', String(FPS), '-i', 'pipe:0', ...args], { stdio: ['pipe', 'inherit', 'inherit'] });
  return p;
};
const pngProc = NO_PNG ? null : mkFF(['-vf', 'vflip', '-start_number', '1', path.join(OUT, 'probe_%04d.png')]);
// optional direct H.264 encode of the same raw stream (no PNG on disk)
const mp4Path = MP4 ? path.resolve(PROJ, String(MP4)) : null;
const mp4Proc = mp4Path ? mkFF(['-vf', 'vflip,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
  '-c:v', 'libx264', '-preset', PRESET, '-crf', CRF, '-profile:v', 'high',
  '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
  '-movflags', '+faststart', mp4Path]) : null;
const writeAsync = (proc, buf) => new Promise((res, rej) => {
  const ok = proc.stdin.write(buf, (e) => e ? rej(e) : res());
  if (!ok) proc.stdin.once('drain', res);
});
const ffDone = (proc) => new Promise((res, rej) => proc.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));

const rows = [];
for (let i = 0; i < times.length; i++) {
  const t = times[i];
  const r = await page.evaluate(async (t) => {
    const c = document.getElementById('out');
    const g = c.getContext('webgl2');
    if (!g || g.isContextLost()) return { lost: true };
    const t0 = performance.now();
    await window.renderFrame(t);
    const t1 = performance.now();
    g.finish();
    const px = new Uint8Array(c.width * c.height * 4);
    g.readPixels(0, 0, c.width, c.height, g.RGBA, g.UNSIGNED_BYTE, px);
    const t2 = performance.now();
    window.__lastPx = px;
    return { renderMs: t1 - t0, readMs: t2 - t1, b64: null, w: c.width, h: c.height };
  }, t);
  if (r.lost) { console.log('[probe] CONTEXT LOST at frame ' + i); break; }
  const buf = await page.evaluate(() => {
    const px = window.__lastPx; window.__lastPx = null;
    let s = ''; const CHUNK = 0x8000;
    for (let i = 0; i < px.length; i += CHUNK) s += String.fromCharCode.apply(null, px.subarray(i, i + CHUNK));
    return btoa(s);
  });
  const raw = Buffer.from(buf, 'base64');
  if (pngProc) await writeAsync(pngProc, raw);
  if (mp4Proc) await writeAsync(mp4Proc, raw);
  rows.push({ t, renderMs: +r.renderMs.toFixed(1), readMs: +r.readMs.toFixed(1), bytes: raw.length });
  if (i === 0 || (i + 1) % 10 === 0) console.log('  frame ' + (i + 1) + '/' + times.length + ' render ' + rows[i].renderMs + ' ms read ' + rows[i].readMs + ' ms');
}
if (pngProc) { pngProc.stdin.end(); await ffDone(pngProc).catch(e => console.log('  png ffmpeg: ' + e.message)); }
if (mp4Proc) { mp4Proc.stdin.end(); await ffDone(mp4Proc).catch(e => console.log('  mp4 ffmpeg: ' + e.message)); console.log('  mp4 -> ' + mp4Path); }

const n = rows.length;
const sum = (k) => rows.reduce((a, r) => a + r[k], 0);
const summary = {
  angle: ANGLE, canvas: [CW, CH], webgl2: glinfo.webgl2, renderer: glinfo.renderer,
  frames: n, avgRenderMs: +(sum('renderMs') / n).toFixed(1), avgReadMs: +(sum('readMs') / n).toFixed(1),
  avgFrameMs: +((sum('renderMs') + sum('readMs')) / n).toFixed(1),
  fps: +(1000 / ((sum('renderMs') + sum('readMs')) / n)).toFixed(2),
  out: OUT, mp4: mp4Path, contextLost: !!meta.contextLost,
};
console.log('[probe] SUMMARY ' + JSON.stringify(summary));
fs.writeFileSync(path.join(OUT, 'probe_summary.json'), JSON.stringify({ summary, glinfo, meta, rows }, null, 2));
await browser.close(); server.close();
process.exit(0);
