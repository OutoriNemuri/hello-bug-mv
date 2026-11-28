#!/usr/bin/env node
/**
 * serve.mjs — 为 mv/ 工程起一个本地静态服务器，然后打开 MV 播放页。
 *
 *   node serve.mjs              # http://127.0.0.1:5173/  并自动打开浏览器
 *   node serve.mjs --port 8080  # 指定端口
 *   node serve.mjs --no-open    # 不自动打开浏览器
 *
 * 服务器支持 Range 请求（音频拖动进度必需）与正确的 MIME。
 * 只读：不会修改工程里的任何文件。
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf('--' + k); return i < 0 ? d : (argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : true); };
const flag = k => argv.includes('--' + k);

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.css': 'text/css; charset=utf-8', '.lrc': 'text/plain; charset=utf-8',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif', '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf',
  '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.m4a': 'audio/mp4', '.flac': 'audio/flac',
  '.mp4': 'video/mp4', '.webm': 'video/webm', '.txt': 'text/plain; charset=utf-8', '.md': 'text/markdown; charset=utf-8',
};

function send(req, res, file, size) {
  const ext = path.extname(file).toLowerCase();
  const type = MIME[ext] || 'application/octet-stream';
  const range = req.headers.range;
  if (range) {
    const m = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (m) {
      let start = m[1] === '' ? size - Number(m[2]) : Number(m[1]);
      let end = m[1] === '' || m[2] === '' ? size - 1 : Number(m[2]);
      if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || start > end || start >= size) {
        res.writeHead(416, { 'content-range': 'bytes */' + size }).end();
        return;
      }
      end = Math.min(end, size - 1);
      res.writeHead(206, {
        'content-type': type, 'content-length': end - start + 1,
        'content-range': 'bytes ' + start + '-' + end + '/' + size,
        'accept-ranges': 'bytes', 'cache-control': 'no-cache',
      });
      fs.createReadStream(file, { start, end }).pipe(res);
      return;
    }
  }
  res.writeHead(200, { 'content-type': type, 'content-length': size, 'accept-ranges': 'bytes', 'cache-control': 'no-cache' });
  if (req.method === 'HEAD') { res.end(); return; }
  fs.createReadStream(file).pipe(res);
}

const server = http.createServer((req, res) => {
  let pathname;
  try { pathname = decodeURIComponent(new URL(req.url, 'http://x').pathname); }
  catch { res.writeHead(400).end('bad request'); return; }
  if (pathname === '/' || pathname === '') pathname = '/index.html';
  const file = path.normalize(path.join(ROOT, pathname));
  if (!file.startsWith(ROOT + path.sep) && file !== path.join(ROOT, 'index.html')) {
    res.writeHead(403).end('403'); return;
  }
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) {
      res.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' }).end('404 ' + pathname);
      return;
    }
    send(req, res, file, st.size);
  });
});

const start = Number(arg('port', 5173));
const ports = start === 5173 ? [5173, 5174, 5175, 5176, 8000, 8080] : [start, start + 1, start + 2];

function listen(p) {
  return new Promise((resolve, reject) => {
    const onError = e => { server.removeListener('listening', onOk); reject(e); };
    const onOk = () => { server.removeListener('error', onError); resolve(p); };
    server.once('error', onError);
    server.once('listening', onOk);
    server.listen(p, '127.0.0.1');
  });
}

let port = null;
for (const p of ports) {
  try { port = await listen(p); break; } catch (e) { if (e.code !== 'EADDRINUSE') throw e; }
}
if (!port) { console.error('所有候选端口都被占用，请用 --port 指定一个空闲端口。'); process.exit(1); }

const url = 'http://127.0.0.1:' + port + '/';
console.log('');
console.log('  「ハロー、バグ」MV Player');
console.log('  ' + url);
console.log('  Ctrl+C 停止服务器');
console.log('');

if (!flag('no-open')) {
  const cmd = process.platform === 'win32' ? ['cmd', ['/c', 'start', '', url]]
    : process.platform === 'darwin' ? ['open', [url]]
    : ['xdg-open', [url]];
  try {
    const child = spawn(cmd[0], cmd[1], { detached: true, stdio: 'ignore' });
    child.on('error', () => console.log('  无法自动打开浏览器，请手动访问上面的地址。'));
    child.unref();
  } catch { console.log('  无法自动打开浏览器，请手动访问上面的地址。'); }
}
