# 策划案：VOCALOID 原创曲《ハロー、バグ》(HELLO, BUG)

> 项目代号：hello-bug ｜ 制作方式：AI 全流程自主制作 ｜ 声库：重音テト（OpenUTAU 日本語統合ライブラリー）
> 文档版本：v1.0 ｜ 日期：2026-11-08 ｜ 负责人：lead（Team Lead）
> 工程根目录：`D:\Workspace\vocaloid-song\`

---

## 0. 一句话目标

从零自主完成一首 **约 3 分 03 秒的日语 VOCALOID 电子摇滚**：作词、作曲、编曲、调教（OpenUTAU/重音テト）、混音，
并用 [vocaloid-style-mv-pipeline](https://github.com/EGSECDA/vocaloid-style-mv-pipeline)（Canvas2D/WebGL2 确定性渲染引擎）
制作一支 **V 家手书风・全程序化（不依赖 AI 生图）** 的歌词 PV，最终交付 1080p33: 成片 + 无损音频 + 歌词/工程/说明文档。

**最终交付物**
| # | 交付物 | 路径 | 规格 |
|---|---|---|---|
| 1 | 成片 MV | `render/mv_hello_bug_1080p.mp4` | 1920×1080 / 30fps / H.264 / AAC 320k |
| 2 | 纯音乐 | `audio/inst_master.wav` | 48kHz / 24bit / 立体声 |
| 3 | 人声 | `audio/vocal_master.wav` | 48kHz / 24bit / 立体声 |
| 4 | 歌曲母带 | `audio/song_master.wav` + `.mp3` | -9 LUFS / -1.0 dBTP |
| 5 | 歌词 | `lyrics/lyrics_ja.txt`、`lyrics/lyrics_zh.txt`、`lyrics/lyrics_mv.lrc` | 日文原文 + 中文翻译 + JIZURA 标记 LRC |
| 6 | 工程与文档 | `docs/CONCEPT.md`、`docs/STORYBOARD.md`、`ustx/song.ustx`、`score/`、`mv/engine/timeline.js` | 可复现 |
| 7 | 检查素材 | `render/stills/`、`render/review_sheets/` | 联系表 + 逐镜静帧 |

---

## 1. 作品设定

| 项 | 设定 |
|---|---|
| 曲名 | **ハロー、バグ**（HELLO, BUG） |
| 副标题 | HELLO, BUG |
| 演唱 | 重音テト（Kasane Teto） |
| 署名 | Music / Lyrics / Movie：**NullP** |
| 曲风 | 电子摇滚（ボカロック）× Future Bass 副歌，4/4，**168 BPM** |
| 调性 | 主调 **B minor**；最终副歌升全音转 **C# minor** |
| 时长 | 128 小节 = **3:02.9**（1 小节 = 1.4286 s） |
| 语言 | 日语演唱；MV 内嵌中文翻译字幕 |
| 情绪弧 | 蓝光中的孤独 → 被删除的恐惧 → 反击的呐喊 → 平静的「我还在这里」 |

### 概念（Concept）

**主题**：屏幕深处一个被标记为「不要」的异常（bug），用歌声证明自己存在。
**Logline**：她在系统里第 0 号错误日志中醒来，被反复「修复」、被清空、被覆盖；每一段副歌都是一次拒绝被删除的呐喊，
最后一次副歌她不再求「别删我」，而是说「连这个错误一起爱吧」。
**意象系统**：扫描线 / 光标 / 错误弹窗 / 同心圆（光碟与雷达）/ 断裂网格 / 红色「×」。
**色彩脚本**：墨黑 `#0A0B0E` × 纸白 `#F2EDE3` × 信号红 `#E5322D`；仅最终副歌引入一点荧青 `#3BE8D0` 作为「被确认存在」的记号。
**反套路**：不走「赛博废墟 + 大场面」的堆量；走 **文字 / 排版 / 几何** 的克制路线——留白多、字重变化大、红黑撞色、单点爆发。

### 副歌钩子（Hook，定稿方向）

> ハロー、バグ　僕はここにいる
> 消せない音で　名前を叫ぶ
> ハロー、バグ　壊れたっていい
> 君の画面に　届くまで
> 0と1の　隙間で生まれた
> ちっぽけな歌が　君を呼ぶ
> ハロー、バグ　間違いだらけの
> この世界ごと　愛してやる

---

## 2. 曲式与时间轴（168 BPM，4/4）

| 段落 | 小节 | 起始时间 | 时长 | 编曲功能 |
|---|---|---|---|---|
| Intro | 1–8 | 0:00.0 | 11.4s | 8bit 琶音 + 心跳 kick + 扫描线噪声，标题 slam |
| A1（Aメロ） | 9–24 | 0:11.4 | 22.9s | E.Piano/FM 琶音 + 弱鼓 + 低音 pad，克制 |
| B1（Bメロ） | 25–32 | 0:34.3 | 11.4s | 失真吉他进入，8 分音符 chug，军鼓 build |
| C1（サビ） | 33–48 | 0:45.7 | 22.9s | 全编制 + Future Bass 超低音 + 字效炸点 |
| Interlude | 49–56 | 1:08.6 | 11.4s | 副歌主题变奏（8bit/拨弦），glitch 过场 |
| A2 | 57–72 | 1:20.0 | 22.9s | A1 加厚：双层人声 + 弦乐 pad |
| B2 | 73–80 | 1:42.9 | 11.4s | 抬升：升位和弦、riser、无鼓 break（半小节） |
| C2 | 81–96 | 1:54.3 | 22.9s | 副歌 2，加入对唱式和声与 stutter |
| Bridge | 97–104 | 2:17.1 | 11.4s | 只有人声 + 心跳 + 电钢琴，末小节 dead stop |
| C3（转调） | 105–120 | 2:28.6 | 22.9s | 升全音 C# minor，全编制 + 荧青点光 |
| Outro | 121–128 | 2:51.4 | 11.4s | 主旋律清唱 + 磁带停机（pitch down），最后一记「ハロー」留白 |

**卡拍规则**：所有剪辑/字效落点使用小节的真实时间（B(n) = (n−1)×1.42857 s），不用 `n×60/BPM` 近似；
停顿点固定在 96→97 小节交界（2:17.1）与 104 小节末（2:28.6 前 0.4s 静默）。

---

## 3. 歌词设计

- **视角**：第一人称「バグ（我）」，对「你（屏幕前的人）」说话；A 段独白，B 段质问，C 段宣言，Bridge 示弱，C3 和解。
- **格律**：每行 7–9 mora；副歌行首固定「ハロー、バグ」形成记忆点；押韵以 /u/、/a/ 尾音为主，句尾多用「〜いる / 〜叫ぶ / 〜まで」。
- **关键词频次控制**：「画面」「消す/消える」「名前」「音」为四个动机词，每段至少出现一次，C3 全部回收。
- **中译**：逐行对齐，控制在 14–18 字，供 MV 字幕使用（不参与演唱）。

**A1 草案**
> 青い光に　溶けてく指先
> 送信ボタンは　まだ震えてる
> 「異常なし」って　告げる声が
> 本当の僕を　上書きしてく

**B1 草案**
> 誰かの正しさで　消される前に
> 声にならない声を　鳴らせ
> 0.1 秒の　ノイズでいい
> ここにいるって　知らせたい

（完整版 → `lyrics/lyrics_ja.txt`；中文 → `lyrics/lyrics_zh.txt`）

---

## 4. 编曲设计

**配器**（全部 Python/numpy 合成，不依赖外部音源）：
- 鼓组：合成 kick（正弦扫频 + click）、snare（噪声 + 带通 + 短混响）、hi-hat/ride、crash、riser、impact。
- 贝斯：saw+sub 双层，低通包络 + 侧链压缩（跟随 kick）。
- 吉他：Karplus-Strong 拨弦 + 波形整形失真，power chord（5 度）；A 段清音分解，B 段起 chug。
- E.Piano：2-operator FM（DX7 Rhodes 思路），副歌改 bell 音色。
- Pad/弦乐：多振荡器去谐 + 慢包络 + 合唱（detune LFO）。
- 8bit 琶音/lead：脉冲波 + 轻微 vibrato。
- FX：白噪 riser、反向 crash、glitch stutter（切片重排）、sub drop。

**混音目标**：母带 −9 LUFS（integrated），真峰值 ≤ −1.0 dBTP；人声与伴奏在中频（1–4 kHz）让人声占位，
侧链量 −3 dB；混响用合成 IR（指数衰减噪声）卷积。所有总线：EQ → 压缩（2:1）→ 限制器（lookahead）。

**编曲红线**：A 段每 4 小节只允许加 1 个新元素；副歌必须比前一段多至少 3 个层次；转调段必须有 1 个全新音色。

---

## 5. 调教（OpenUTAU + 重音テト）设计

- **声库**：`C:\Users\Akamaru\Documents\OpenUtau\Singers\重音テト OU用日本語統合ライブラリー`（多子库：単独音/連続音/力み/ささやき/叫び/エッジ…）
- **音素器**：`JapanesePresampPhonemizer`（prefs.json 已为该库设置）
- **歌词录入**：假名（与歌词文件一致），由 OpenUTAU 音素器处理 CVVC 连接。
- **调教策略**（按段落分层）：
  - A 段：单音源「単独音/ささやき」，低力度，气声感，句尾息「〜」；vibrato 延迟 200ms 起、深度 18 cents。
  - B 段：切「力み音源」，attack 变硬，发音速度（consonant velocity）提升，句首加 30ms 抢拍。
  - C 段：主库「連続音」，vibrato 深度 30–45 cents、速率 5.8 Hz；长音前 1/8 加 scoop（-60 cents 上滑）；强拍加 accent。
  - Bridge：切「ささやき」+ 压低 velocity，只有呼吸与心跳。
  - C3：主库 + 「叫び音源」叠层（不同 track 混合），最强化。
- **生成方式**：`scripts/vocal/build_ustx.py` 从 `score/melody.json`（音高、时值、歌词、表情曲线）生成 `.ustx`（YAML），
  音符表情包含 `vibrato`/`depth`/`pitch` 控制点；再由 GUI 自动化导出 WAV（OpenUTAU 0.1.576，File → Export）。
- **验收**（无法人耳试听，用客观指标）：
  1. 音高准确率：对导出人声做 f0 提取（自相关/谱峰），与目标 MIDI 比对，稳定段偏差 ≤ 25 cents 的比例 ≥ 90%。
  2. 时值准确率：音符起音误差 ≤ 30 ms 的比例 ≥ 90%。
  3. 无声库缺音（导出日志无 missing phoneme）。
  4. 频谱检查：人声 200 Hz–8 kHz 能量正常、无明显爆音/截断（峰值 ≤ −3 dBFS）。

---

## 6. PV 设计（vocaloid-style-mv-pipeline）

- **基座**：克隆模板 `skills/vocaloid-style-mv/template` → `vocaloid-song/mv/`，使用其 Canvas2D 场景层 + JIZURA 文字层 + WebGL2 后期。
- **无 AI 生图 → 全程序化美术**：不生成角色插画；用 **排版 / 几何 / 粒子 / 线稿剪影** 构成画面：
  自定义场景：`cursorField`（光标群）、`scanBand`（扫描线带）、`errorCard`（错误弹窗卡）、`redX`（红色 × 的涌现）、
  `ringRadar`（同心圆）、`gridBreak`（断裂网格）、`glyphRain`（字形雨）、`whiteOut`（白场）。
- **分镜结构**（对应曲式，约 26 镜）：Intro 标题 slam → A1 光标/字句浮现 → B1 红色 × 逼近 → C1 网格炸裂 + 字效爆发 →
  Interlude glitch 蒙太奇 → A2 剪影 + 扫描线 → B2 无鼓段纯文字 → C2 同心圆扩张 → Bridge 全黑 + 单行字 →
  C3 白场 + 荧青 → Outro 停机 + 片尾卡（credits）。
- **卡拍**：直接使用我方生成的 `analysis/audio.json`（精确 BPM 网格 + 段落表），不跑 librosa 检测（自产歌曲已知真值）。
- **机器预算（关键约束）**：Intel HD 3000 / 4 GB RAM / 无独显 → WebGL2 走 SwiftShader 软渲染。
  先 **720p 预览全片**测吞吐，再决定 1080p 正式渲染的并行度（最多 2 进程）；预计 1080p30 单帧 0.5–1.2 s。
- **竖版 9:16**：若时间允许，用引擎原生重排输出（加分项，非必需）。

---

## 7. 技术与环境事实（已勘察）

| 项 | 状态 |
|---|---|
| OS / 硬件 | Windows，Intel HD Graphics 3000，4 GB RAM，屏幕 1366×768，C: 53.7 GB 可用 / D: 5.6 GB |
| Python | 系统 3.13.14（仅 numpy，**pip 网络极慢/易挂**）；DSH 自带 python：`C:\Users\Akamaru\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（含 numpy 2.3.5 / Pillow 12.3 / pandas）**优先使用** |
| Node | DSH 自带：`...\dependencies\node\bin\node.exe`（需自行 npm/pnpm 装 Playwright） |
| 浏览器 | Edge `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe` |
| ffmpeg | **缺失** → 方案 A：pip `imageio-ffmpeg`；方案 B：下载 static build；方案 C：用 Node 的 ffmpeg-static |
| OpenUTAU | `C:\Program Files\OpenUTAU\OpenUtau.exe`，版本 0.1.576；数据目录 `C:\Users\Akamaru\Documents\OpenUtau`；无外部 resampler（用内置 Worldline/Classic 渲染） |
| 声库 | 重音テト（OU 日本語統合，多子库）、足立レイ ver3.5.0、鳯ネムリ（英文） |
| 网络 | GitHub/PyPI 可达；`git` 用 `D:\Workspace\.tools\mingit\cmd\git.exe`，**必须** `-c http.sslBackend=schannel`（否则证书错误）；`web_fetch` 工具坏，改用 `Invoke-WebRequest` |
| 生图 | **无**（无 Codex CLI / 无图像模型）→ PV 改为全程序化美术 |
| MV 参考库 | `D:\Workspace\ref\vocaloid-style-mv-pipeline`（已浅克隆，含 skill/references/template/demo） |

---

## 8. 里程碑

| 里程碑 | 内容 | 验收标准 | 预算 |
|---|---|---|---|
| **M0 环境** | python/node/ffmpeg/Playwright/WebGL2 冒烟；OpenUTAU 可自动化打开并导出 | `ffmpeg -version` OK；Playwright 无头 Edge 出 1 帧 PNG；OpenUTAU 导出 4 秒测试句 WAV | 1 轮 |
| **M1 词曲** | 歌词定稿（日/中/LRC）+ 旋律 MIDI（`score/melody.json`）+ 和弦表 | 全曲 128 小节音符与歌词一一对应；旋律覆盖全曲；和弦进行无平行五度等硬伤 | 1 轮 |
| **M2 编曲** | `scripts/arrange/` 合成引擎 + 全曲伴奏 | `inst_master.wav` 时长 3:02.9±0.1s；无削波；分段能量曲线符合曲式；每段配器按 §4 到位 | 2 轮 |
| **M3 调教** | `.ustx` 生成 + 导出人声 | §5 四项客观验收全过；人声 3:02.9 全曲对齐 | 2–3 轮 |
| **M4 混音** | 人声+伴奏混音、母带 | −9 LUFS / −1.0 dBTP；人声清晰度（1–4 kHz 相对能量）达标；无爆音 | 1–2 轮 |
| **M5 PV** | 模板搭建 + 分镜 + timeline.js + 场景 | 720p 预览全片可看；26 镜全部落拍；无闪烁/错位 | 2–3 轮 |
| **M6 成片** | 1080p 渲染 + 混流 + 检查 | 成片 3:02.9；音画同步 ≤ 1 帧；联系表逐镜复核通过 | 2 轮 |
| **M7 交付** | 文档/署名/打包 | 交付物清单 §0 全部存在且可播放；credits 含 重音テト／小山乃舞世 | 1 轮 |

---

## 9. 分工与写作用域（并行安全）

| 角色 | 负责 | 写作用域（互不重叠） |
|---|---|---|
| **lead** | 策划、歌词、旋律/和弦、混音母带、验收、最终组装 | `lyrics/`、`docs/`、`audio/master/`、`score/melody.json` |
| **arranger** | 合成器/鼓机/混音引擎，产出伴奏 | `scripts/arrange/`、`audio/inst/`、`score/arrangement.json` |
| **tuner** | `.ustx` 生成、OpenUTAU 调教与导出、人声客观验收 | `scripts/vocal/`、`ustx/`、`audio/vocal/` |
| **pv** | MV 工程、场景、timeline、渲染 | `mv/`、`render/` |

规则：同一时刻只允许 1 个 OpenUTAU GUI 会话；重渲染任务串行（内存 4 GB）；每个角色产出先落盘再报告。

---

## 10. 风险与回退

| # | 风险 | 概率 | 回退方案 |
|---|---|---|---|
| R1 | OpenUTAU GUI 导出自动化失败 | 中 | 退化为手动分句渲染（一次 16 小节）+ 脚本拼接；或改用 `File→Export` 快捷键路径 |
| R2 | 软渲染 WebGL2 太慢/不支持 | 中 | 降 720p 或 540p 出片；关闭 post 重效果（bloom/CA）后仅保留调色；或纯 Canvas2D 场景（无 WebGL post） |
| R3 | pip 装不上 librosa/ffmpeg | 高 | 全部用 DSH python + numpy/Pillow 手写；ffmpeg 用 imageio-ffmpeg 或 Node static 包 |
| R4 | 人声质量不达标（无法试听） | 中 | 客观指标 + 频谱图人工看；加强调教参数（vibrato/scoop/子库切换）；最差用双轨叠层掩盖 |
| R5 | 4 GB 内存导致渲染 OOM | 中 | 单进程渲染，分段输出后拼接；降低帧缓存 |
| R6 | 节奏/音高与 PV 不对齐 | 低 | 我方生成 `audio.json` 作为唯一真值源 |
| R7 | 声库使用条款 | 低 | 已读：非商用免费，须署名「重音テト」「小山乃舞世」→ 片尾卡与 README 落实 |

---

## 11. 版权与署名（必做）

- 重音テト音声ライブラリー © 小山乃舞世 2008 All Rights Reserved.（非商用免费；须署名，禁止冒充版权信息）
- 本作原创：词曲/编曲/调教/PV 均本项目自主制作，署名 **NullP**。
- 片尾卡：`Music / Lyrics / Movie：NullP` + `Vocal：重音テト（© 小山乃舞世）` + `MV engine: vocaloid-style-mv-pipeline (NikusonP, MIT)` + `JIZURA (852wa, MIT)`。

## 12. 验收清单（终验）

- [ ] 成片可播放、时长 3:02.9±0.2s、1920×1080、30fps、音画同步
- [ ] 音频母带 −9 LUFS / 真峰值 ≤ −1 dBTP，无削波
- [ ] 人声有歌词、音高准确、无缺音、无爆音
- [ ] 全片字效/剪辑落在小节拍点上（抽查 ≥ 10 处）
- [ ] 联系表逐镜无穿帮、无文字出画、无闪白误用
- [ ] credits 完整、署名正确
- [ ] docs / 工程文件齐全可复现
