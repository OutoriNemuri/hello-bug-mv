import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { pathToFileURL } from 'node:url';
const ROOT = 'D:/Workspace/vocaloid-song/mv';
const srv = http.createServer((q,s)=>{ let p=decodeURIComponent(q.url.split('?')[0]); if(p==='/')p='/engine/index.html';
  const f=path.join(ROOT,p); fs.readFile(f,(e,b)=>{ if(e){s.writeHead(404).end('404');return;} s.writeHead(200).end(b); }); });
await new Promise(r=>srv.listen(0,'127.0.0.1',r)); const P=srv.address().port;
const pw = await import(pathToFileURL(path.join(ROOT,'node_modules','playwright','index.js')).href);
const chromium = pw.chromium || pw.default.chromium;
const b = await chromium.launch({channel:'msedge', headless:true, args:['--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const pg = await (await b.newContext()).newPage();
pg.on('pageerror', e=>console.log('PAGEERROR', e.message));
pg.on('console', m=>{ if(/error/.test(m.type())) console.log('CONSOLE', m.text().slice(0,200)); });
await pg.goto('http://127.0.0.1:'+P+'/engine/index.html', {waitUntil:'domcontentloaded'});
const res = await pg.evaluate(async ()=>{
  const meta = await window.ready;
  const out = { meta, title: window.Z && Z.TITLE, nShots: (Z.SHOTS||[]).length,
    shots: (Z.SHOTS||[]).slice(0,14).map(s=>[s.id, +s.t0.toFixed(2), +s.t1.toFixed(2), s.scene]),
    sceneNames: Object.keys(Z.SCENES||{}).length, clock: !!Z.clock, audioDur: Z.audio && Z.audio.duration };
  const c = document.getElementById('out');
  const gl = c.getContext('webgl2');
  out.glSame = !!gl;
  const stats = async (t) => {
    try { await window.renderFrame(t); } catch(e){ return { t, err: String(e && e.message) }; }
    const w = c.width, h = c.height;
    const px = new Uint8Array(w*h*4);
    gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,px);
    let mn=255, mx=0, sum=0, nonzero=0, a0=0;
    for (let i=0;i<px.length;i+=4*97){ const v=px[i]; if(v<mn)mn=v; if(v>mx)mx=v; sum+=v; if(v)nonzero++; if(!px[i+3])a0++; }
    const n = Math.ceil(px.length/(4*97));
    return { t, min:mn, max:mx, mean:+(sum/n).toFixed(1), nonzeroPct:+(100*nonzero/n).toFixed(1), alphaZeroPct:+(100*a0/n).toFixed(1), glErr: gl.getError() };
  };
  out.frames = [];
  for (const t of [0, 2, 5, 10]) out.frames.push(await stats(t));
  return out;
});
console.log(JSON.stringify(res,null,2).slice(0,3000));
await b.close(); srv.close(); process.exit(0);
