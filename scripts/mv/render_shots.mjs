#!/usr/bin/env node
/**
 * render_shots.mjs -- render a time range of the「ハロー、バグ」MV to a single H.264 mp4.
 *
 * Wraps scripts/mv/probe_frame.mjs (headless Edge + WebGL2 readPixels + ffmpeg rawvideo).
 * Work is split into segments so a crash / stop only loses one segment; segments are encoded
 * separately (identical settings) and concatenated with -c copy, then the audio is muxed in.
 *
 *   node scripts/mv/render_shots.mjs --from 45.714 --to 75.714 --w 1280 --h 720 \
 *        --out mv/render/preview_30s.mp4 --audio audio/final_master.wav
 *
 * options
 *   --from S --to S       time range in seconds (default 0 .. 186)
 *   --from-frame N --to-frame N   frame range (overrides --from/--to; exact for CI sharding)
 *   --fps N               default 30
 *   --w N --h N           1280x720 default (1080p: --w 1920 --h 1080); the engine re-lays out
 *   --out FILE            default mv/render/mv_hello_bug.mp4
 *   --audio FILE          optional; trimmed to the same range, encoded AAC 320k
 *   --crf N --preset P    x264 settings (default 20 / veryfast while drafting, 19 / slow for master)
 *   --seg N               frames per segment (default 600 = 20 s @30fps)
 *   --keep                keep the per-segment mp4s in <out>.parts/
 *   --dry                 print the plan and exit
 */
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const cjsRequire = createRequire(import.meta.url);
function ffmpegBin() {
  try { return cjsRequire('@ffmpeg-installer/ffmpeg').path; } catch (e) { return 'ffmpeg'; }
}

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJ = path.resolve(__dirname, '..', '..');
const ROOT = path.join(PROJ, 'mv');
const NODE = process.execPath;
const PROBE = path.join(__dirname, 'probe_frame.mjs');
const FFMPEG = process.env.FFMPEG || ffmpegBin();

const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf('--' + k); return i < 0 ? d : (argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : true); };
const flag = k => argv.includes('--' + k);

const FPS = Number(arg('fps', 30));
const FROMF = arg('from-frame', null);
const TOF = arg('to-frame', null);
const FROM = FROMF !== null ? Number(FROMF) / FPS : Number(arg('from', 0));
const TO = TOF !== null ? Number(TOF) / FPS : Number(arg('to', 186));
const W = Number(arg('w', 1280)), H = Number(arg('h', 720));
const OUT = path.resolve(PROJ, String(arg('out', 'mv/render/mv_hello_bug.mp4')));
const AUDIO = arg('audio', null) ? path.resolve(PROJ, String(arg('audio'))) : null;
const CRF = String(arg('crf', '20'));
const PRESET = String(arg('preset', 'veryfast'));
const SEG = Number(arg('seg', 600));
const KEEP = flag('keep');

const totalFrames = TOF !== null ? Math.max(1, Number(TOF) - Number(FROMF)) : Math.max(1, Math.round((TO - FROM) * FPS));
const parts = Math.max(1, Math.ceil(totalFrames / SEG));
const partDir = OUT.replace(/\.mp4$/i, '') + '.parts';
const run = (exe, args, label) => new Promise((res, rej) => {
  const t0 = Date.now();
  const p = spawn(exe, args, { stdio: ['ignore', 'inherit', 'inherit'], cwd: PROJ });
  p.on('close', c => { if (c === 0) { console.log('[render] ' + label + ' ok in ' + ((Date.now() - t0) / 1000).toFixed(1) + ' s'); res(); } else rej(new Error(label + ' exit ' + c)); });
});

console.log('[render] ' + totalFrames + ' frames  ' + W + 'x' + H + ' @' + FPS + '  ' + (TO - FROM).toFixed(2) + ' s  ->  ' + OUT);
console.log('[render] ' + parts + ' segment(s) of <= ' + SEG + ' frames');
if (flag('dry')) process.exit(0);

fs.mkdirSync(partDir, { recursive: true });
const segFiles = [];
for (let i = 0; i < parts; i++) {
  const startFrame = i * SEG;
  const n = Math.min(SEG, totalFrames - startFrame);
  const t0 = FROM + startFrame / FPS;
  const f = path.join(partDir, 'seg_' + String(i).padStart(3, '0') + '.mp4');
  segFiles.push(f);
  if (fs.existsSync(f)) { console.log('[render] segment ' + i + ' exists, skipping'); continue; }
  console.log('[render] segment ' + i + '/' + (parts - 1) + '  t=' + t0.toFixed(3) + '  ' + n + ' frames');
  await run(NODE, [PROBE, '--start', String(t0), '--frames', String(n), '--fps', String(FPS),
    '--w', String(W), '--h', String(H), '--out', path.join(partDir, 'f' + i), '--no-png',
    '--mp4', f, '--crf', CRF, '--preset', PRESET,
    '--timeout', String(Math.max(600000, n * 8000))], 'segment ' + i);
}

// concat (identical encoder settings -> stream copy)
const list = path.join(partDir, 'list.txt');
fs.writeFileSync(list, segFiles.map(f => "file '" + f.replace(/\\/g, '/') + "'").join('\n') + '\n');
const merged = path.join(partDir, 'merged.mp4');
await run(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', merged], 'concat');

// audio mux
const finalArgs = ['-hide_banner', '-loglevel', 'error', '-y', '-i', merged];
if (AUDIO && fs.existsSync(AUDIO)) {
  finalArgs.push('-ss', String(FROM), '-t', String((TO - FROM)), '-i', AUDIO, '-map', '0:v', '-map', '1:a',
    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '320k', '-shortest');
} else { finalArgs.push('-c', 'copy'); if (AUDIO) console.log('[render] audio not found: ' + AUDIO); }
finalArgs.push(OUT);
await run(FFMPEG, finalArgs, 'mux');

if (!KEEP) { try { fs.rmSync(partDir, { recursive: true, force: true }); } catch (e) {} }
const st = fs.statSync(OUT);
console.log('[render] DONE ' + OUT + '  ' + (st.size / 1048576).toFixed(1) + ' MB');
