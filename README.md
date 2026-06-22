# zimeiti-ripper · 短视频扒稿工具

给一个**小红书 / 抖音视频链接**（或本地视频/音频文件），自动扒下来转成**逐字稿 + 带时间轴字幕**。

```
链接 → 下载视频 → 抽音频 → 火山引擎转写 → 字幕.srt + 逐字稿.txt
```

- **下载层全免费开源**（小红书用 XHS-Downloader，抖音用 yt-dlp）
- **只有转写收费**：火山引擎（豆包同源）ASR，新用户送 20 小时，之后约 ¥4.5/小时

---

## 安装（macOS）

```bash
# 1. 系统依赖
brew install ffmpeg yt-dlp

# 2. 一键安装（克隆下载器 + 建 venv + 生成 .env）
chmod +x setup.sh && ./setup.sh

# 3. 配置火山凭证：打开 .env，填入你自己的 APPID / Token
#    开通地址见 .env.example 里的说明（送 20 小时免费额度）
```

## 用法

```bash
# 小红书 / 抖音 链接（自动识别平台并下载）
python3 rip.py "https://xhslink.com/xxxx"
python3 rip.py "https://v.douyin.com/xxxx"

# 本地视频/音频文件（跳过下载，直接转写）
python3 rip.py --file "/path/to/video.mp4"

# 指定输出目录
python3 rip.py "<链接>" --out ./我的稿子
```

产物在 `downloads/<时间戳>/`：

| 文件 | 内容 |
|---|---|
| `字幕.srt` | 带时间轴字幕（几分几秒说了啥，可直接导进剪辑软件） |
| `逐字稿.txt` | 纯文本逐字稿 |
| `utterances.json` | 带时间戳的原始句子 |

## 常见问题

- **小红书下不了高清**：在 `XHS-Downloader/Volume/settings.json` 里配上你的登录 cookie。
- **抖音下载失败**：抖音偶尔要 cookie，可给 yt-dlp 加 `--cookies-from-browser chrome`，或改用 [TikTokDownloader](https://github.com/JoeanAmier/TikTokDownloader)。
- **火山报 1022**：你的 APPID 没开通「音视频字幕生成」服务，去控制台开一下。
- **火山报 1002/401**：凭证填错了，检查 `.env`。

## 可选：Claude Code 用户

`skills/video-ripper/` 是一个 Claude Code skill，装进 `~/.claude/skills/` 后，在对话里说「扒这个视频出逐字稿：<链接>」即可，还能让 Claude 顺手做按话题分段和爆款拆解。非 Claude Code 用户忽略即可，命令行 `rip.py` 已经够用。

## 致谢 / 开源依赖

- [XHS-Downloader](https://github.com/JoeanAmier/XHS-Downloader) — 小红书下载
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — 抖音/通用视频下载
- 火山引擎语音识别（音视频字幕生成）

> ⚠️ 仅供学习和个人内容创作使用，请遵守各平台条款与版权规定。
