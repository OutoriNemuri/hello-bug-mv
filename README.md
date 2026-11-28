# ハロー、バグ (HELLO, BUG) — VOCALOID MV

An original VOCALOID song and its music video, made end to end in code:
**lyrics → arrangement (numpy synthesis) → vocal tuning (OpenUTAU) → mix → deterministic WebGL/Canvas MV → H.264 render.**

全工程自製：作詞 → 編曲（numpy 自寫合成器）→ 調教（OpenUTAU + 重音テト）→ 混音 → 決定論的 WebGL/Canvas MV → 逐幀渲染。

- Music / Lyrics / Movie: **NullP**
- Vocal: **重音テト** (Kasane Teto) — 重音テト OU用日本語統合ライブラリー
- 「重音テト」© 小山乃舞世 2008 / 「Kasane Teto」© Manae Oyama
- 168 BPM, 4/4, 128 bars, 3:02.857, B minor → C# minor (bar 105)
- Non-commercial doujin work. See [docs/CREDITS.md](docs/CREDITS.md).

## Layout

```
docs/        PLAN.md (企画書), CREDITS.md, MV_ENV_REPORT.md
lyrics/      lyrics_ja.txt, lyrics_zh.txt
score/       structure.json (sections / chords / tick clock), melody.json
scripts/     arrange/ mix/ vocal/ mv/   (all generation + render tooling)
audio/       final_master.wav  (the mixed master used by the MV)
ustx/        hello_bug_vocal.ustx   (OpenUTAU tuning project, 702 notes)
mv/          engine/ (Canvas2D scenes + JIZURA lyric layer + WebGL2 post), analysis/, tools/, audio/
```

## The MV engine

Every frame is a pure function of song time `t`. The stage is:

1. **scene layer** — 24 parameterised Canvas2D scenes (title slam, cursor field, red X, grid break, error-card montage, concentric rings, beam, end card, …)
2. **text layer** — JIZURA lyric typography driven by `mv/engine/lyrics_timing.js` (per-syllable timing derived from the ustx notes)
3. **post layer** — WebGL2: line jitter, OKLab colour grade, bloom, chromatic aberration, glitch, radial blur, grain, flash, plus 13 transition types

Rendering is headless: Playwright drives a browser, `gl.readPixels` streams raw RGBA into ffmpeg, and shots are concatenated and muxed with the master audio.

```bash
node scripts/mv/render_shots.mjs --from 0 --to 186 --w 1920 --h 1080 \
     --out mv/render/mv_hello_bug.mp4 --audio audio/final_master.wav \
     --crf 19 --preset veryfast --seg 450
```

On this machine (Intel HD 3000, software WebGL2 via SwiftShader) a single 720p frame costs
≈1.0–1.3 s on average, but 7–15 s/frame inside the busiest chorus scene — so the full film is
rendered as a **time-sharded matrix on GitHub Actions** instead: see
[`.github/workflows/render-mv.yml`](.github/workflows/render-mv.yml).

## CI rendering

The workflow splits the 5580-frame film into N equal time shards (default 12), renders each on its
own ubuntu runner (SwiftShader WebGL2 + bundled Chromium), then a merge job concatenates the
segments with `-c copy` and muxes `audio/final_master.wav` (AAC 320k).

Because the engine is deterministic and stateless, shards are bit-for-bit identical to a monolithic
render. Japanese fonts are provided by `fonts-noto-cjk`.

## Licence

- Code in this repository: MIT.
- Song, lyrics, arrangement and video: © NullP — please keep the credit block above.
- 重音テト voicebank: used under its non-commercial licence; voicebank data is **not** redistributed here.
- `mv/jizura/` is a build of [JIZURA](https://github.com/852wa/JIZURA) (see `mv/jizura/app/JIZURA_LICENSE.txt`).
- Engine lineage: [vocaloid-style-mv-pipeline](https://github.com/EGSECDA/vocaloid-style-mv-pipeline) (MIT, by NikusonP).
