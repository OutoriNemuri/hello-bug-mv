# MV 播放器（ブラウザ用エントリ）

「ハロー、バグ」MV 的浏览器播放入口。引擎是 `engine/`（Canvas2D 场景 + JIZURA 歌词 + WebGL2 后期），
播放器用音频时间驱动 `window.renderFrame(t)`，不需要先渲染成 mp4。

## 打开方式

### Windows（推荐）
双击 **`start_player.cmd`**。它会启动本地服务器并自动打开浏览器。

### 手动
在本目录（`mv/`）执行：

```bash
node serve.mjs
# 打开 http://127.0.0.1:5173/
```

没有 Node 时：

```bash
python -m http.server 8000
# 打开 http://127.0.0.1:8000/
```

> 不能直接双击 `index.html`：引擎需要 `fetch()` 读取 `analysis/*.json`，`file://` 下浏览器会拦截。
> 直接打开时页面会给出提示和命令。

## 快捷键

| 键 | 作用 |
|---|---|
| Space / K | 播放 / 暂停 |
| ← / → | 后退 / 前进 5 秒 |
| J / L | 后退 / 前进 10 秒 |
| F | 全屏 |
| M | 静音 |
| D | 显示帧率 / 单帧耗时 |
| Home / End | 跳到开头 / 结尾 |

## 说明

- 音频：`audio/song.wav`（`vocaloid-song/audio/final_master.wav` 的副本）。如果缺失，播放器会依次尝试
  `audio/final_master.wav`、`../audio/final_master.wav`，也可以把音频文件直接拖进页面。
- 引擎按音频时间实时渲染；如果机器较慢会自动丢帧，声音不会跑偏。
- 全片 186 秒（含 3.1 秒片尾卡）。
- 需要支持 WebGL2 的浏览器（Chrome / Edge）。若字体文件未下载，文字会回退到系统字体。
