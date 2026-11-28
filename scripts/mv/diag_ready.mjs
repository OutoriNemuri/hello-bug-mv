import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { pathToFileURL } from 'node:url';
const ROOT = 'D:/Workspace/vocaloid-song/mv';
const srv = http.createServer((q,s)=>{ let p=decodeURIComponent(q.url.split('?')[0]); if(p==='/')p='/engine/index.html';
  const f=path.join(ROOT,p); fs.readFile(f,(e,b)=>{ if(e){s.writeHead(404).end('404');return;} s.writeHead(200,{'content-type':p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.json')?'application/json':'application/octet-stream'}).end(b); }); });
await new Promise(r=>srv.listen(0,'127.0.0.1',r)); const P=srv.address().port;
const pw = await import(pathToFileURL(path.join(ROOT,'node_modules','playwright','index.js')).href);
const chromium = pw.chromium || pw.default.chromium;
const b = await chromium.launch({channel:'msedge', headless:true, args:['--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const pg = await (await b.newContext()).newPage();
pg.on('response', r=>{ if(r.status()>=400) console.log('HTTP', r.status(), r.url().replace('http://127.0.0.1:'+P,''), (r.request().resourceType())); });
pg.on('pageerror', e=>console.log('PAGEERROR', e.message, '\n', (e.stack||'').split('\n').slice(0,6).join('\n')));
pg.on('console', m=>console.log('CONSOLE['+m.type()+']', m.text().slice(0,300)));
await pg.goto('http://127.0.0.1:'+P+'/engine/index.html', {waitUntil:'domcontentloaded'});
const res = await pg.evaluate(async ()=>{
  const out={};
  for (const p of ['analysis/audio.json','analysis/envelope_30fps.json','assets/style/palettes.json','analysis/lyrics_mv.lrc']) {
    try { const r = await fetch(p); out[p] = r.status; } catch(e){ out[p]='EX '+e.message; }
  }
  out.fontsStatus = document.fonts.status;
  try { const m = await Promise.race([window.ready, new Promise((_,rej)=>setTimeout(()=>rej(new Error('timeout 20s')),20000))]); out.ready='OK '+JSON.stringify(m); }
  catch(e){ out.ready='ERR '+(e && (e.stack||e.message)); }
  return out;
});
console.log(JSON.stringify(res,null,2));
await b.close(); srv.close(); process.exit(0);
