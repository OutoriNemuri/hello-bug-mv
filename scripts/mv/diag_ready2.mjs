import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { pathToFileURL } from 'node:url';
const ROOT = 'D:/Workspace/vocaloid-song/mv';
const srv = http.createServer((q,s)=>{ let p=decodeURIComponent(q.url.split('?')[0]); if(p==='/')p='/engine/index.html';
  const f=path.join(ROOT,p); fs.readFile(f,(e,b)=>{ if(e){s.writeHead(404).end('404');return;} s.writeHead(200,{'content-type':p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.json')?'application/json':'application/octet-stream'}).end(b); }); });
await new Promise(r=>srv.listen(0,'127.0.0.1',r)); const P=srv.address().port;
const pw = await import(pathToFileURL(path.join(ROOT,'node_modules','playwright','index.js')).href);
const chromium = pw.chromium || pw.default.chromium;
const b = await chromium.launch({channel:'msedge', headless:true, args:['--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--disable-dev-shm-usage','--mute-audio','--disable-background-timer-throttling','--disable-renderer-backgrounding']});
const pg = await (await b.newContext({viewport:{width:1280,height:720}})).newPage();
pg.on('pageerror', e=>console.log('PAGEERROR', e.message));
pg.on('console', m=>{ if(/error|warn/.test(m.type())) console.log('CONSOLE['+m.type()+']', m.text().slice(0,200)); });
await pg.goto('http://127.0.0.1:'+P+'/engine/index.html', {waitUntil:'domcontentloaded'});
const glinfo = await pg.evaluate(()=>{ const c=document.createElement('canvas'); const g=c.getContext('webgl2'); return {ok:!!g, r: g&&g.getParameter(g.RENDERER)}; });
console.log('glinfo', JSON.stringify(glinfo));
const res = await pg.evaluate(async ()=>{
  const out={};
  try { const m = await Promise.race([window.ready, new Promise((_,rej)=>setTimeout(()=>rej(new Error('TIMEOUT')),30000))]); out.ready='OK '+JSON.stringify(m); }
  catch(e){ out.ready='ERR '+e.name+': '+e.message+' | '+(e.stack||'').split('\n').slice(0,4).join(' // '); }
  return out;
});
console.log(JSON.stringify(res,null,2));
await b.close(); srv.close(); process.exit(0);
