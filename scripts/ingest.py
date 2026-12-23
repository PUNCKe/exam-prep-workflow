import argparse
import csv
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEO_DIR = ROOT / "01_视频"
AUDIO_DIR = ROOT / "02_音频"
TRANS_DIR = ROOT / "03_转写"
NOTES_DIR = ROOT / "04_考点"
MANIFEST = ROOT / "course_manifest.csv"
FIELDS = ["lecture", "date", "topic", "video", "audio", "transcript", "notes", "status", "updated"]
BAD = '<>:"/\\|?*'
AUDIO_EXTS = {".m4a", ".aac", ".mp3", ".wav", ".opus", ".ogg", ".flac"}


def safe_name(s):
    return "".join(c for c in s if c not in BAD).strip()


def build_stem(lecture, date, topic):
    parts = [f"第{int(lecture):02d}讲"]
    if date:
        parts.append(date)
    if topic:
        parts.append(safe_name(topic))
    return "_".join(parts)


def probe_duration(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True,
    )
    return float(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else 0.0


def probe_audio_codec(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True,
    )
    return r.stdout.strip()


def extract_audio(src, dst, force=False):
    if dst.exists() and not force:
        print(f"[skip] 音轨已存在：{dst.name}")
        return
    code = ["-c:a", "copy"] if probe_audio_codec(src) == "aac" else ["-c:a", "aac", "-b:a", "96k"]
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", *code, str(dst)],
        check=True,
    )
    print(f"[ok] 已提取音轨：{dst.name}（{dst.stat().st_size/1024/1024:.0f} MB）")


def update_manifest(row):
    rows = []
    if MANIFEST.exists():
        with open(MANIFEST, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    rows = [r for r in rows if r.get("lecture") != row["lecture"]]
    rows.append(row)

    def lecture_key(r):
        m = re.match(r"\s*(\d+)", r.get("lecture") or "")
        return (int(m.group(1)) if m else 0, r.get("date") or "")

    rows.sort(key=lecture_key)
    with open(MANIFEST, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    subprocess.run([sys.executable, str(ROOT / "scripts/make_index.py")], check=True)


def main():
    ap = argparse.ArgumentParser(description="单集入库：下载、校验、转写、纠错、更新索引")
    ap.add_argument("--lecture", required=True, help="讲次，如 8")
    ap.add_argument("--url", help="预签名视频直链")
    ap.add_argument("--file", help="已有视频或音频文件，跳过下载")
    ap.add_argument("--date", default="", help="录制日期，如 2026-11-05")
    ap.add_argument("--topic", default="", help="本讲主题")
    ap.add_argument("--force", action="store_true", help="强制重新下载、提取和转写")
    ap.add_argument("--audio-only", action="store_true", help="只保留音轨，转写后删除临时视频")
    ap.add_argument("--keep-video", action="store_true", help="配合 --audio-only，保留视频")
    args = ap.parse_args()

    if args.file and Path(args.file).suffix.lower() in AUDIO_EXTS:
        args.audio_only = True

    stem = build_stem(args.lecture, args.date, args.topic)
    video = VIDEO_DIR / f"{stem}.mp4"
    audio = AUDIO_DIR / f"{stem}.m4a"
    transcript = TRANS_DIR / f"{stem}.txt"
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    TRANS_DIR.mkdir(parents=True, exist_ok=True)
    if args.audio_only:
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    temp_video = False
    if args.audio_only:
        if args.file:
            src = Path(args.file)
            if not src.exists():
                sys.exit(f"媒体文件不存在：{src}")
            if src.suffix.lower() in AUDIO_EXTS:
                if audio.exists() and not args.force:
                    print(f"[skip] 音轨已存在：{audio.name}")
                else:
                    shutil.copy2(src, audio)
                    print(f"[ok] 已复制音轨：{audio.name}")
            else:
                if video.exists() and not args.force:
                    print(f"[skip] 视频已存在：{video.name}")
                else:
                    shutil.copy2(src, video)
                    temp_video = True
                    print(f"[ok] 已复制视频：{video.name}")
                print("[2/4] 提取音轨")
                extract_audio(video, audio, args.force)
        else:
            if audio.exists() and not args.force:
                print(f"[skip] 音轨已存在：{audio.name}")
            else:
                if video.exists() and not args.force:
                    print(f"[skip] 视频已存在：{video.name}")
                else:
                    if not args.url:
                        sys.exit("缺少 --url 或 --file")
                    print("[1/4] 下载视频")
                    subprocess.run(
                        [sys.executable, str(ROOT / "scripts/fetch.py"), args.url, str(video), "8"],
                        check=True,
                    )
                    temp_video = True
                print("[2/4] 提取音轨")
                extract_audio(video, audio, args.force)
    else:
        if args.file:
            src = Path(args.file)
            if not src.exists():
                sys.exit(f"视频文件不存在：{src}")
            if video.exists() and not args.force:
                print(f"[skip] 视频已存在：{video.name}")
            else:
                shutil.copy2(src, video)
                print(f"[ok] 已复制视频：{video.name}")
        elif video.exists() and not args.force:
            print(f"[skip] 视频已存在：{video.name}")
        else:
            if not args.url:
                sys.exit("缺少 --url 或 --file")
            print("[1/3] 下载视频")
            subprocess.run(
                [sys.executable, str(ROOT / "scripts/fetch.py"), args.url, str(video), "8"],
                check=True,
            )

    media = audio if args.audio_only else video
    duration = probe_duration(media)
    if duration <= 0:
        sys.exit(f"媒体校验失败：{media}")
    print(f"[ok] 时长 {duration/60:.1f} 分钟，大小 {media.stat().st_size/1024/1024:.0f} MB")

    if transcript.exists() and not args.force:
        print(f"[skip] 转写稿已存在：{transcript.name}")
    else:
        print("[3/4] 转写" if args.audio_only else "[2/3] 转写")
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/transcribe.py"), str(media), str(transcript)],
            check=True,
        )

    print("[4/4] 术语纠错与可读稿" if args.audio_only else "[3/3] 术语纠错与可读稿")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/clean.py"), str(transcript)],
        check=True,
    )

    if args.audio_only and temp_video and video.exists() and not args.keep_video:
        video.unlink()
        print(f"[ok] 已删除临时视频：{video.name}")

    notes = next(iter(NOTES_DIR.glob(f"*第{int(args.lecture):02d}讲*")), None)
    status = "已提炼" if notes else "已转写"
    update_manifest({
        "lecture": f"{int(args.lecture):02d}",
        "date": args.date,
        "topic": args.topic,
        "video": video.name if video.exists() else "",
        "audio": audio.name if audio.exists() else "",
        "transcript": transcript.name,
        "notes": notes.name if notes else "",
        "status": status,
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })

    print("\n完成：")
    if video.exists():
        print(f"  视频：{video}")
    if audio.exists():
        print(f"  音轨：{audio}")
    print(f"  转写：{transcript}")
    print(f"  可读稿：{transcript.with_name(transcript.stem + '_readable.md')}")
    print(f"  索引：{ROOT / 'course_index.md'}")
    print("下一步：读可读稿，按 templates/考点提炼模板.md 产出考点，再运行 make_index.py 更新状态。")


if __name__ == "__main__":
    main()
