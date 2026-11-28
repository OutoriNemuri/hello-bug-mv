import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const ROOT = 'D:/Workspace/vocaloid-song/mv';
const PAGE = 'D:/Workspace/vocaloid-song/scripts/mv/gltest.html';
const srv = http.createServer((q,s)=>{ s.writeHead(200,{'content-type':'text/html'}).end(fs.readFileSync(PAGE)); });
await new Promise(r=>srv.listen(0,'127.0.0.1',r)); const P=srv.address().port;
const pw = await import(pathToFileURL(path.join(ROOT,'node_modules','playwright','index.js')).href);
const chromium = pw.chromium || pw.default.chromium;
const variants = [
  ['default', ['--enable-unsafe-swiftshader','--ignore-gpu-blocklist']],
  ['swiftshader', ['--enable-unsafe-swiftshader','--use-angle=swiftshader','--use-gl=angle']],
  ['disable-gpu', ['--disable-gpu','--enable-unsafe-swiftshader']],
];
for (const [name, args] of variants) {
  const b = await chromium.launch({channel:'msedge', headless:true, args});
  const pg = await (await b.newContext()).newPage();
  pg.on('console', m=>{ const s=m.text(); if(/WebGL|lost|fail/i.test(s)) console.log('   ', name, '|', s.slice(0,140)); });
  await pg.goto('http://127.0.0.1:'+P+'/', {waitUntil:'load'});
  for (const [w,h] of [[1920,1080],[1280,720],[960,540]]) {
    const r = await pg.evaluate(([w,h])=>window.testGL(w,h).catch(e=>({ok:false,why:String(e)})), [w,h]);
    console.log(name.padEnd(12), (w+'x'+h).padEnd(10), JSON.stringify(r));
  }
  await b.close();
}
srv.close(); process.exit(0);
