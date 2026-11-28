# MV 渲染环境可行性报告（vocaloid-style-mv-pipeline @ 本机）

> 角色：pv。日期：2026-11-08。机器：Intel Core i3-2350M（2C/4T, 2.30 GHz）、3.95 GB RAM、Intel HD Graphics 3000、无独显、
> Windows、D: 剩余 4.9 GB / C: 剩余 49 GB。
> 结论先讲：**全链路可以跑通，无需独显，但只能单进程串行；1080p 全片实测量级 ≈ 2 小时 45 分（仅渲染），加编码 3.5–4.5 小时。
> 720p 是更现实的迭代档（≈1 小时 35 分渲染）。最大的新风险不是 WebGL，而是磁盘（4.9 GB）——必须直出 mp4 或按镜头分段。**

---

## 1. 环境事实（已核实）

| 项 | 值 |
|---|---|
| Node | v24.21.0（DSH 自带 `...\dependencies\node\bin\node.exe`） |
| 包管理 | pnpm 11.28.5（`...\dependencies\pnpm\bin\pnpm.mjs`）；**无 npm** |
| Playwright | 1.65.0（`mv/node_modules`，用 `channel:'msedge'`，不下载 Chromium） |
| 浏览器 | Edge（系统安装版），headless 由 Playwright 驱动 |
| ffmpeg / ffprobe | `mv/node_modules/.pnpm/@ffmpeg-installer+ffmpeg@1.1.0/node_modules/@ffmpeg-installer/win32-x64/ffmpeg.exe`，**FFmpeg 4.1 / 20181217-f22fcd4**（系统未装） |
| GPU 路径 | 无独显 → ANGLE + SwiftShader（Vulkan 软渲染），CPU 算 |
| JIZURA | 已克隆 @ fc16bfe43ea4 并本地构建 `mv/jizura/app/jizura_engine.js`（2.19 MB, v0.10.1） |
| 字体 | **未下载**（`tools/fetch_fonts.py`，约 260 MB）；已打本地补丁让引擎在缺字体时回退系统字体 |

### 1.1 安装步骤（可复现，总耗时约 3 分钟，含网络）

```powershell
$NODE = "C:\Users\Akamaru\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe"
$PNPM = "C:\Users\Akamaru\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\pnpm\bin\pnpm.mjs"
$GIT  = "D:\Workspace\.tools\mingit\cmd\git.exe"

# 1) 模板搬到工作区（不改 ref）
robocopy "D:\Workspace\ref\vocaloid-style-mv-pipeline\skills\vocaloid-style-mv\template" ^
         "D:\Workspace\vocaloid-song\mv" /E /NFL /NDL

# 2) JS 依赖（24 s）
Set-Location "D:\Workspace\vocaloid-song\mv"
& $NODE $PNPM install --registry=https://registry.npmmirror.com

# 3) JIZURA 歌词引擎（克隆 20 s + 打包 1 s）
& $GIT -c http.sslBackend=schannel clone --depth 1 https://github.com/852wa/JIZURA vendor/JIZURA
& $NODE tools\build_jizura_bundle.mjs

# 4) ffmpeg（47 s）
& $NODE $PNPM add -D @ffmpeg-installer/ffmpeg
```

坑：`pnpm add` 不接受 `--no-frozen-lockfile`；`package.json` 里的 `jizura:clone` 脚本在 `type:module` 下用 `require` 会失败，故手写 git 命令。

### 1.2 与 SKILL 清单的差异

| SKILL 要求 | 本机状态 | 影响 |
|---|---|---|
| Node 20+ | ✅ 24.21 | — |
| Python 3.10+ | ✅ DSH python（numpy/Pillow/pandas） | 仅分析/审片表格用 |
| ffmpeg/ffprobe | ✅ 内置静态版 4.1（无 ffprobe） | 编码可用；**ffprobe 缺失**，校验改用 `ffmpeg -i` 解析 stderr |
| Edge/Chrome | ✅ msedge channel | — |
| NVIDIA GPU / NVENC | ❌ | 只能 libx264（CPU），编码 0.5–0.9 s/帧 |
| Google Fonts TTF | ❌ 未下载 | 文字回退系统字体，字形与设计稿不同 |
| Blender / 生图 / 对齐栈 | 不涉及 | 本 PV 为全程序化 2D/WebGL |

---

## 2. WebGL2 支持结论（关键验证 a）

页面内实测（`webgl2.getParameter`）：

```
WebGL2      = true
RENDERER    = ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)
VERSION     = WebGL 2.0 (OpenGL ES 3.0 Chromium)
扩展数       = 29
MAX_TEXTURE_SIZE = 8192
EXT_color_buffer_float / half_float = true / true   ← engine 的 rgba16f bloom 链可跑
```

**启动参数是生死线**：必须 `--disable-gpu --enable-unsafe-swiftshader --ignore-gpu-blocklist`。
只加 `--enable-unsafe-swiftshader` 时，页面 load 后 WebGL context **立即丢失**
（`gl.getError()=37442 CONTEXT_LOST_WEBGL`、控制台 `WebGL: CONTEXT_LOST_WEBGL: loseContext: context lost`），
readPixels 全 0，出图全黑——这个现象极易被误判成"引擎不支持软渲染"。
加上 `--disable-gpu` 后连续 30 帧零丢失。

> 推测：Edge 在有 GPU 进程时把 context 挂在 D3D11/WARP 上，HD3000 驱动不支持所需的 GL 特性，context 被回收；
> `--disable-gpu` 强制纯 SwiftShader 路径才稳定。

---

## 3. 抓帧链路（已验证）

`window.renderFrame(t)` → `gl.finish()` → `gl.readPixels(RGBA)` →（base64）→ Node → 单个 ffmpeg 进程
`-f rawvideo -pix_fmt rgba -s 1920x1080 -r 30 -i pipe:0 -vf vflip` → PNG 序列 和/或 直出 mp4。

- 放弃 `canvas.toDataURL()` / `toBlob()`：1080p 单帧 PNG 编码 1.6–2.2 s，且字符串过 IPC 更慢。
- readPixels 本身不慢（无后处理时 1080p 仅 **1.4 ms**）；慢的是它触发的 GPU 管线 flush。

---

## 4. 性能实测（关键验证 b/c，30 帧连续）

首帧（冷启动、含 shader 编译）实测 2.7–3.6 s，稳态见下表，取值为 30 帧平均。
测试条件：`engine/index.html` 默认 demo 时间轴（`蛍火`，11 个 shot），t 从 4.0 s 起按 30 fps 网格，
单 Playwright page、单 ffmpeg，冷启动含 shader 编译。

| 分辨率 | avg render (JS) | avg read (GPU flush) | **avg 帧耗时** | 等效 fps |
|---|---|---|---|---|
| 1920×1080 | 490.5 ms | 1309.2 ms | **1799.7 ms** | 0.56 |
| 1280×720 | 465.1 ms | 575.3 ms | **1040.4 ms** | 0.96 |
| 960×540 | 375.0 ms | 332.6 ms | **707.6 ms** | 1.41 |
| 1920×1080（关后处理） | 274.5 ms | 1.4 ms | **275.9 ms** | 3.62 |

读数含义：
- **1080p 时后处理占了 85% 的时间**（1.80 s 里 1.52 s 是 post：boil/glitch/zoomBlur/CA/LUT → bloom → flash/grain/dither）。
- JS 侧场景绘制（Canvas2D + 文字层）几乎不随分辨率变化（375→490 ms），说明它是逻辑/文字开销，不是填充率。
- 从 1080p→720p 像素少 2.25×，但只快 1.73×，因为 post 的固定开销跟着降、JS 不降。

### 4.1 并行 worker = 负优化（实测）

2 个进程各渲 15 帧（1080p），总墙钟 **130.7 s**；单进程渲 30 帧只需约 54 s。
并行后各自掉到 0.49–0.52 fps，**总吞吐反而降到 1/2.4**。
原因：SwiftShader 自身已吃满 2C/4T，且 4 GB 内存下两个 Edge + 两套 GL 上下文开始抢内存。
→ **生产必须 workers=1 串行。**

---

## 5. 整片耗时预估（5486 帧 = 182.857 s × 30 fps）

| 方案 | 渲染 | 编码（x264, 4.1） | 合计（单进程） |
|---|---|---|---|
| **1080p30** | 5486 × 1.80 s = 9 875 s ≈ **2 h 45 m** | 5486 × 0.5–0.9 s = 46–82 min | **≈ 3.5–4.5 h** |
| **720p30** | 5486 × 1.04 s = 5 705 s ≈ **1 h 35 m** | ≈ 5 486 × 0.3 s = 27 min | **≈ 2–2.5 h** |
| 540p30 | 5486 × 0.71 s = 3 884 s ≈ **1 h 05 m** | ≈ 20 min | ≈ 1.5 h |
| 1080p30 关后处理（草稿） | 5486 × 0.28 s = 1 514 s ≈ **25 min** | — | ≈ 45 min |

补充：
- 若改为直出 mp4（同一进程里边渲边编），实测单帧涨到 ≈2.2 s（编码抢 CPU），总时长与"先 PNG 后编码"相当，
  但**省掉 1080p 13 GB 的中间 PNG**（见 §7）。
- 上述是 demo 场景；本片 26 个镜头若用更少的 post pass / 更轻的 grain，1080p 有望压到 1.2–1.4 s/帧。
- 机器空闲与否影响巨大：实测同一段 30 帧 x264 编码在"机器有其他负载"时从 15 s 涨到 84–89 s（4–6 倍）。
  **渲染期间不要跑别的重型任务，也不要同时开浏览器。**

---

## 6. ffmpeg 方案（关键验证 5）

选方案 A：`@ffmpeg-installer/ffmpeg`（npm 静态包，无需外网下载 exe），已随 pnpm 落地。

- 二进制：`mv/node_modules/.pnpm/@ffmpeg-installer+ffmpeg@1.1.0/node_modules/@ffmpeg-installer/win32-x64/ffmpeg.exe`
- 版本：FFmpeg 4.1（20181217-f22fcd4）。**libx264 / aac 均可用**，无需 NVENC。
- **无 ffprobe**：校验用 `ffmpeg -i file.mp4` 读 stderr。

### 6.1 30 帧 PNG → mp4（已成功）

```powershell
ffmpeg -y -framerate 30 -start_number 1 -i "render\probe\f30_1080p\probe_%04d.png" `
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" `
  -c:v libx264 -preset slow -crf 19 -profile:v high -colorspace bt709 `
  -color_primaries bt709 -color_trc bt709 -color_range tv -movflags +faststart out.mp4
```

结果：`Duration 1.00 s / 1920x1080 / 30 fps / h264 High / yuv420p(tv, bt709) / 44.8 Mbps / 5.6 MB / 24.7 s`。
BT.709 标签正确（`yuv420p(tv, bt709)`）。

### 6.2 音频 mux（已成功）

`-i video.mp4 -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k`
→ `Video: h264 (High) ... 30 fps` + `Audio: aac (LC) 44100 Hz`，一次通过。正式交付再加 `apad=whole_dur`、不要 `-shortest`。

### 6.3 分段渲染 + 拼接（已成功）

两个 15 帧片段（同参数）经 concat demuxer `-f concat -safe 0 -c copy` 拼成 1.00 s 完整片，无花屏、标识正确。
这是本项目推荐的生产形态（可断点续渲）。

### 6.4 码率警告

这套画风（颗粒 + 噪声 + 高对比）极吃码率：**CRF19 1080p ≈ 45 Mbps，CRF20 ≈ 26 Mbps，720p CRF20 ≈ 10 Mbps**。
3 分钟 1080p 母版若按 26 Mbps ≈ **580 MB**。建议：
- 母版：CRF19–20，accept 500–600 MB；
- 分享版：CRF22–23 + 把 engine 的 grain 从 0.06 降到 0.03（grain 是码率主因，降它几乎不损失观感）；
- 发布平台会二次转码，母版高码率是好事，但别把 45 Mbps 当常态。

---

## 7. 磁盘（新发现的最大风险）

- D: 仅剩 **4.9 GB**（C: 49 GB）。
- 1080p PNG 单帧 1.4–2.4 MB → 5486 帧 **≈ 13 GB**，放不下；720p 也要 ≈ 6 GB，仍然放不下。
- 对策（按推荐顺序）：
  1. **直出 mp4**：`probe_frame.mjs --mp4 out.mp4 --no-png`（已实现并验证），零中间文件；
  2. **按镜头分段**：每镜渲 PNG → 编码成 segment → 删 PNG → 最后 concat（每镜 ≤ 300 帧 ≈ 700 MB，安全）；
  3. 中间帧写 C: 临时目录再搬。

---

## 8. 坑与解决办法（按踩坑顺序）

1. **WebGL context lost**（全黑图）→ 必须 `--disable-gpu`（§2）。
2. **`toDataURL` 抓帧全透明** → 不是渲染失败，是 context lost 的次生现象；改用 readPixels 后消失。
3. **`document.fonts.load()` 拒绝 → `window.ready` 永久 pending**（模板会在缺 TTF 时卡死）→
   本地补丁：`engine/timeline.js:228` 三处 `document.fonts.load(...)` 加 `.catch(() => null)`；
   `engine/core/main.js:182` 的 `await document.fonts.ready` 包 try/catch。
   **这是本地改动，升级模板时会被覆盖，需重打。**
4. **静态服务器 MIME**：`.css` 若返回 `application/octet-stream`，浏览器不应用 @font-face（调试时误以为 ready 正常）。
5. **Playwright ESM 导入**：从 `scripts/mv/` 里必须
   `import(pathToFileURL(ROOT/node_modules/playwright/index.js))` 再取 `.default.chromium`；裸 `import 'playwright'` 报 ERR_MODULE_NOT_FOUND。
6. **run_code 单次 120 s 硬期限**：长任务一律 `run_in_background` + `job_output` 轮询。
7. **PowerShell 反引号续行**与 TS 模板字符串冲突 → 用数组 `join("\n")` 拼命令。
8. **pnpm add 不支持 `--no-frozen-lockfile`**（只有 `pnpm install` 支持）。
9. 早期 `mv/render/probe` 下留了几个全黑调试图，已清理。

---

## 9. 产物清单（都在 `vocaloid-song/render/probe/`）

| 文件 | 说明 |
|---|---|
| `f30_1080p/probe_0001..0030.png` + `probe_summary.json` | 1080p 30 帧序列 + 每帧 render/read 耗时 |
| `f30_720p/`, `f30_540p/` | 同上的 720p / 540p |
| `probe30_1080p.mp4` | 30 帧 → H.264 High CRF19 1080p30，BT.709，1.00 s / 5.6 MB |
| `probe30_av.mp4` | 上者 + AAC 320k 测试音轨（mux 链路验证） |
| `concat_test.mp4` | 两段拼接验证 |
| `direct_test.mp4` | 直出 mp4（无 PNG 中间）验证 |
| `f30_1080p.log`, `f30_720p.log` | 完整运行日志 |

单帧内容抽检 `f30_1080p/probe_0030.png`（t=4.97 s）：夜空 + 颗粒 + 萤火 + HUD
（`蛍火 / HOTARUBI`、`SEC.00 INTRO`、`00:04:29`、`BAR 004 / 128`、`♪=168.0`）——文字层正常，
说明即便没有设计字体，引擎的 layout 也没崩。

---

## 10. 生产脚本

`scripts/mv/probe_frame.mjs`（通用渲染器，已生产可用）：

```
node scripts/mv/probe_frame.mjs [--frames N] [--start S] [--times a,b,c] [--fps 30]
     [--w 1920 --h 1080] [--out DIR] [--mp4 FILE] [--no-png]
     [--crf 18] [--preset veryfast] [--nopost] [--angle nogpu|default|swiftshader|d3d11]
     [--url engine/index.html] [--timeout 900000]
```

- `--w/--h`：服务端改写 `index.html` 的 canvas 尺寸（不改文件），用于 720p/540p 测试。
- `--mp4`：同一路 raw 流并行 tee 一份 H.264，无需 PNG 落盘。
- `--nopost`：禁用 `Z.post.render`（草稿/性能定位用，输出为无后处理画面）。
- 默认 `--angle nogpu`（正确路径）；`--angle default` 用来复现 context lost。

数据桩：`scripts/mv/make_stub_analysis.py` 生成 `mv/analysis/audio.json`（128 小节 / 11 段 / 182.857 s）
+ `envelope_30fps.json`，与本曲 168 BPM 网格一致，供真实音频未就绪时渲染。

---

## 11. 下一步建议

1. **定档位**：迭代/审片走 **720p（1.04 s/帧）**，定稿走 1080p 分段渲染（每镜一渲一编）；能否接受 2 h45 m 的母版渲染是关键排期项。
2. **分镜分段脚本**：按 timeline 的 26 个 shot 切 `--start/--times`，逐段渲染→编码→删帧→concat；断点续跑。建议先写 `scripts/mv/render_shots.mjs`。
3. **草稿模式**：先 `--nopost`（25 min 出全片）核对节奏/构图/文字，再开 post 出正式版。**这是最省时间的迭代方式**。
4. **字体**：跑 `mv/tools/fetch_fonts.py`（约 260 MB，GitHub raw）；若网络不行，锁定系统字体并接受字形差异。
   注意字体一换，文字层的换行/宽度会变，需重新审片。
5. **性能优化（若 1080p 太慢）**：优先砍 post——grain 与 dither 各是一个 full-res pass，关掉可省 ~30%；
   其次把 bloom 降到 1/2 分辨率（engine 里改 RT 尺寸），预计可到 1.2 s/帧。
6. **编码策略**：生产用 `--crf 18 --preset veryfast` 直出分段（0.3–0.5 s/帧），最后一段 `concat` + 音轨 mux 成母版；
   若时间充裕，结尾对母版重编一次 `-preset slow -crf 19` 提升压缩率。
7. **磁盘**：正式生产前清理 D:（目标 ≥15 GB 或严格直出），否则会中途 OOM 失败。
