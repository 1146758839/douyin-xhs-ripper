#!/usr/bin/env python3
"""
rip.py —— 视频扒稿机械核心
小红书/抖音链接 或 本地视频/音频 → 字幕.srt + 逐字稿.txt + utterances.json

只做机械活（下载 → 抽音频 → 火山转写 → 生成 SRT/纯文本）。
转写用火山引擎（豆包同源）ASR，凭证从 .env 或环境变量读取。

用法:
  python rip.py "<小红书/抖音链接>"            # 自动识别平台并下载
  python rip.py --file "<本地mp4或mp3路径>"     # 跳过下载，直接转写
  python rip.py "<链接>" --out "<输出目录>"

依赖: ffmpeg、yt-dlp（抖音）、XHS-Downloader（小红书，见 setup.sh）
火山凭证: 在同目录 .env 里配 BYTEDANCE_VC_APPID / BYTEDANCE_VC_TOKEN（见 .env.example）
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib import request as urlreq

# ---- 路径常量 ----
TOOLS_DIR = Path(__file__).resolve().parent
XHS_DIR = TOOLS_DIR / "XHS-Downloader"
DEFAULT_OUT_ROOT = TOOLS_DIR / "downloads"

VC_SUBMIT = "https://openspeech.bytedance.com/api/v1/vc/submit"
VC_QUERY = "https://openspeech.bytedance.com/api/v1/vc/query"


def load_env():
    """从脚本同目录 .env 读取凭证（不覆盖已存在的环境变量）"""
    env_file = TOOLS_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def log(msg):
    print(f"[rip] {msg}", flush=True)


def run(cmd, **kw):
    log("$ " + " ".join(str(c) for c in cmd))
    return subprocess.run(cmd, check=True, **kw)


# ---------- 1. 下载 ----------
def detect_platform(s):
    if os.path.exists(s):
        return "file"
    if "xiaohongshu.com" in s or "xhslink.com" in s:
        return "xhs"
    if "douyin.com" in s or "iesdouyin.com" in s:
        return "douyin"
    raise SystemExit(f"无法识别平台（既不是本地文件，也不是小红书/抖音链接）: {s}")


def download_xhs(url, tmp_dir):
    py = XHS_DIR / ".venv" / "bin" / "python"
    if not py.exists():
        raise SystemExit("没找到 XHS-Downloader 的 venv，请先跑 ./setup.sh")
    run([str(py), str(XHS_DIR / "main.py"),
         "--url", url, "--work_path", str(tmp_dir), "--folder_name", "raw"])
    mp4s = list((tmp_dir / "raw").glob("*.mp4"))
    if not mp4s:
        raise SystemExit("XHS-Downloader 没下到 mp4（可能需要在 XHS-Downloader/Volume/settings.json 配 cookie）")
    return max(mp4s, key=lambda p: p.stat().st_size)


def download_douyin(url, tmp_dir):
    out_tpl = str(tmp_dir / "douyin.%(ext)s")
    run(["yt-dlp", "-o", out_tpl, url])
    vids = [p for p in tmp_dir.glob("douyin.*") if p.suffix in (".mp4", ".webm", ".mkv")]
    if not vids:
        raise SystemExit("yt-dlp 没下到视频（抖音可能需要 cookie，可改用 TikTokDownloader）")
    return vids[0]


# ---------- 2. 抽音频 ----------
def extract_audio(video_path, out_dir):
    audio = out_dir / "audio.mp3"
    run(["ffmpeg", "-i", str(video_path), "-q:a", "0", "-map", "a",
         "-y", str(audio), "-loglevel", "error"])
    return audio


# ---------- 3. 火山转写 ----------
def vc_transcribe(audio_path):
    appid = os.environ.get("BYTEDANCE_VC_APPID")
    token = os.environ.get("BYTEDANCE_VC_TOKEN")
    if not appid or not token or appid.startswith("你的"):
        raise SystemExit("缺少火山凭证：请把 .env.example 复制成 .env 并填入你自己的 "
                         "BYTEDANCE_VC_APPID / BYTEDANCE_VC_TOKEN")

    submit_url = (f"{VC_SUBMIT}?appid={appid}&language=zh-CN&use_punc=True&use_itn=True")
    data = audio_path.read_bytes()
    req = urlreq.Request(submit_url, data=data, method="POST", headers={
        "Content-Type": "audio/mpeg",
        "Authorization": f"Bearer;{token}",
    })
    with urlreq.urlopen(req) as r:
        sub = json.load(r)
    if sub.get("code") != 0:
        raise SystemExit(f"火山提交失败: {sub}")
    task_id = sub["id"]
    log(f"火山任务已提交 task_id={task_id}，轮询结果中…")

    query_url = f"{VC_QUERY}?appid={appid}&id={task_id}&blocking=1"
    for attempt in range(30):
        req = urlreq.Request(query_url, headers={"Authorization": f"Bearer;{token}"})
        with urlreq.urlopen(req) as r:
            res = json.load(r)
        code = res.get("code")
        if code == 0:
            log(f"转写完成，共 {len(res.get('utterances', []))} 句")
            return res["utterances"]
        if code == 2000:
            log(f"处理中（第 {attempt+1} 次）…")
            time.sleep(5)
            continue
        raise SystemExit(f"火山查询失败: code={code} {res.get('message')}")
    raise SystemExit("火山转写超时")


# ---------- 4. 生成产物 ----------
def ms_to_srt(ms):
    h, m, s, ms2 = ms // 3600000, (ms % 3600000) // 60000, (ms % 60000) // 1000, ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms2:03d}"


def write_srt(utterances, path):
    lines = []
    for i, u in enumerate(utterances, 1):
        lines.append(str(i))
        lines.append(f"{ms_to_srt(u['start_time'])} --> {ms_to_srt(u['end_time'])}")
        lines.append(u["text"])
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_plain(utterances, path):
    path.write_text("".join(u["text"] for u in utterances), encoding="utf-8")


# ---------- 主流程 ----------
def main():
    load_env()
    ap = argparse.ArgumentParser(description="视频扒稿机械核心")
    ap.add_argument("input", nargs="?", help="小红书/抖音链接")
    ap.add_argument("--file", help="本地视频/音频文件路径（跳过下载）")
    ap.add_argument("--out", help="输出目录（默认 downloads/<时间戳>）")
    args = ap.parse_args()

    source = args.file or args.input
    if not source:
        ap.error("请提供链接，或用 --file 指定本地文件")

    platform = "file" if args.file else detect_platform(source)
    log(f"输入类型: {platform}")

    out_dir = Path(args.out) if args.out else DEFAULT_OUT_ROOT / time.strftime("%Y%m%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"输出目录: {out_dir}")

    if platform == "file":
        src = Path(source)
        audio = src if src.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac") else extract_audio(src, out_dir)
    else:
        tmp = out_dir / "_dl"
        tmp.mkdir(exist_ok=True)
        video = download_xhs(source, tmp) if platform == "xhs" else download_douyin(source, tmp)
        log(f"已下载: {video.name}")
        final_video = out_dir / video.name
        video.replace(final_video)
        audio = extract_audio(final_video, out_dir)

    utterances = vc_transcribe(audio)

    write_srt(utterances, out_dir / "字幕.srt")
    write_plain(utterances, out_dir / "逐字稿.txt")
    (out_dir / "utterances.json").write_text(
        json.dumps(utterances, ensure_ascii=False, indent=2), encoding="utf-8")

    log("✅ 完成。产物:")
    log(f"   {out_dir/'字幕.srt'}")
    log(f"   {out_dir/'逐字稿.txt'}")
    print(f"RIP_OUT_DIR={out_dir}")


if __name__ == "__main__":
    main()
