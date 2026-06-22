#!/usr/bin/env bash
# 一键安装：检查系统依赖 + 克隆小红书下载器 + 建 venv
set -e
cd "$(dirname "$0")"

echo "==> 1. 检查系统依赖"
for c in ffmpeg yt-dlp python3 git; do
  if command -v "$c" >/dev/null 2>&1; then
    echo "   ✅ $c"
  else
    echo "   ❌ 缺 $c —— macOS 装法：brew install $c（yt-dlp 也可 pip install -U yt-dlp）"
    MISSING=1
  fi
done
[ -n "$MISSING" ] && { echo "请先装齐上面缺的依赖再重跑"; exit 1; }

echo "==> 2. 克隆小红书下载器 XHS-Downloader（开源免费）"
if [ ! -d XHS-Downloader ]; then
  git clone --depth 1 https://github.com/JoeanAmier/XHS-Downloader.git
fi
echo "==> 3. 建 XHS-Downloader 的 venv 并装依赖"
if [ ! -d XHS-Downloader/.venv ]; then
  python3 -m venv XHS-Downloader/.venv
  XHS-Downloader/.venv/bin/pip install -q -i https://pypi.tuna.tsinghua.edu.cn/simple -r XHS-Downloader/requirements.txt
fi

echo "==> 4. 配置火山凭证"
if [ ! -f .env ]; then
  cp .env.example .env
  echo "   已生成 .env —— 请打开它填入你自己的火山 APPID / Token"
else
  echo "   .env 已存在，跳过"
fi

echo ""
echo "✅ 安装完成。用法："
echo "   python3 rip.py \"<小红书/抖音链接>\""
echo "   python3 rip.py --file \"<本地mp4/mp3>\""
echo "（抖音用系统 yt-dlp 下载；小红书用刚装的 XHS-Downloader）"
