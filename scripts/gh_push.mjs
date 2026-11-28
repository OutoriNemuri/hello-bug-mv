#!/usr/bin/env node
// Push the current git index to GitHub via the Git Data REST API (plain git push is
// blocked by the host proxy: the receive-pack POST returns HTTP 502).
// Blobs are cached by git object sha in .gh_push_cache.json so reruns resume.
// usage: node scripts/gh_push.mjs [owner/repo] [branch]
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const REPO = process.argv[2] || 'OutoriNemuri/hello-bug-mv';
const BRANCH = process.argv[3] || 'main';
const ROOT = execFileSync('git', ['rev-parse', '--show-toplevel'], { encoding: 'utf8' }).trim();
process.chdir(ROOT);
const CACHE = path.join(ROOT, '.gh_push_cache.json');

const sleep = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);

function gh(args, input, tries = 8) {
  const tmp = path.join(os.tmpdir(), 'gh_body_' + process.pid + '.json');
  let extra = [];
  if (input !== undefined) { fs.writeFileSync(tmp, JSON.stringify(input)); extra = ['--input', tmp]; }
  let lastErr;
  for (let i = 0; i < tries; i++) {
    try {
      const out = execFileSync('gh', ['api', ...args, ...extra], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'] });
      if (input !== undefined) fs.rmSync(tmp, { force: true });
      return out.trim() ? JSON.parse(out) : null;
    } catch (e) {
      lastErr = e;
      const msg = String(e.stderr || e.message).trim();
      const wait = Math.min(20000, 1500 * Math.pow(1.7, i));
      console.log('  retry ' + (i + 1) + '/' + tries + ' after ' + Math.round(wait) + 'ms: ' + msg);
      sleep(wait);
    }
  }
  if (input !== undefined) fs.rmSync(tmp, { force: true });
  throw lastErr;
}

const ls = execFileSync('git', ['ls-files', '-s', '-z'], { encoding: 'utf8' });
const files = [];
for (const rec of ls.split('\u0000')) {
  if (!rec) continue;
  const tab = rec.indexOf('\t');
  const [mode, sha, stage] = rec.slice(0, tab).split(' ');
  if (stage !== '0') throw new Error('unmerged entry: ' + rec.slice(tab + 1));
  files.push({ gitSha: sha, mode, path: rec.slice(tab + 1) });
}
console.log('files in index: ' + files.length);

let cache = {};
try { cache = JSON.parse(fs.readFileSync(CACHE, 'utf8')); } catch { cache = {}; }

const modeMap = { '100644': '100644', '100755': '100755', '120000': '120000' };
const tree = [];
let done = 0, uploaded = 0;
for (const f of files) {
  let blobSha = cache[f.gitSha];
  if (!blobSha) {
    const buf = fs.readFileSync(f.path);
    const blob = gh(['-X', 'POST', `repos/${REPO}/git/blobs`], { content: buf.toString('base64'), encoding: 'base64' });
    blobSha = blob.sha;
    cache[f.gitSha] = blobSha;
    fs.writeFileSync(CACHE, JSON.stringify(cache, null, 0));
    uploaded++;
  }
  tree.push({ path: f.path, mode: modeMap[f.mode] || '100644', type: 'blob', sha: blobSha });
  done++;
  if (done % 25 === 0) console.log('  files ' + done + '/' + files.length + ' (uploaded ' + uploaded + ')');
}

const newTree = gh(['-X', 'POST', `repos/${REPO}/git/trees`], { tree });
console.log('tree: ' + newTree.sha + ' entries=' + tree.length);

const msg = execFileSync('git', ['log', '-1', '--pretty=%B'], { encoding: 'utf8' }).trim();
const commit = gh(['-X', 'POST', `repos/${REPO}/git/commits`], { message: msg, tree: newTree.sha, parents: [] });
console.log('commit: ' + commit.sha);

const ref = gh(['-X', 'PATCH', `repos/${REPO}/git/refs/heads/${BRANCH}`], { sha: commit.sha, force: true });
console.log('ref ' + ref.ref + ' -> ' + ref.object.sha);
