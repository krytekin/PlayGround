#!/usr/bin/env python3
"""Native messaging host: receives a YouTube URL from the extension and runs yt-dlp."""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from urllib.parse import urlparse

OUT_DIR = os.path.expanduser("~/Downloads/YouTube")
ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
EXTRA_PATHS = ["~/.local/bin", "/usr/local/bin", "/opt/homebrew/bin", "/usr/bin"]

# Fixed mapping: extension input never reaches the command line except the validated URL.
QUALITY_ARGS = {
    "best": ["-f", "bv*+ba/b"],
    "1080": ["-f", "bv*[height<=1080]+ba/b[height<=1080]/b"],
    "720": ["-f", "bv*[height<=720]+ba/b[height<=720]/b"],
    "480": ["-f", "bv*[height<=480]+ba/b[height<=480]/b"],
    "audio": ["-x", "--audio-format", "mp3"],
}
PROGRESS_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")


if sys.platform == "win32":
    import msvcrt
    # Native messaging is binary; stop Windows from translating newlines.
    msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
    msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)


def read_message():
    raw = sys.stdin.buffer.read(4)
    if len(raw) < 4:
        return None
    (length,) = struct.unpack("<I", raw)
    return json.loads(sys.stdin.buffer.read(length).decode("utf-8"))


def send(obj):
    data = json.dumps(obj).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
    sys.stdout.buffer.flush()


def valid_url(url):
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme == "https" and p.hostname in ALLOWED_HOSTS


def find_ytdlp():
    path = os.pathsep.join([os.environ.get("PATH", "")] + [os.path.expanduser(p) for p in EXTRA_PATHS])
    return shutil.which("yt-dlp", path=path)


def download(msg):
    url, quality = msg.get("url", ""), msg.get("quality", "best")
    if not valid_url(url):
        return send({"type": "error", "message": "Not a valid YouTube URL."})
    if quality not in QUALITY_ARGS:
        return send({"type": "error", "message": "Unknown format."})
    ytdlp = find_ytdlp()
    if not ytdlp:
        return send({"type": "error", "message": "yt-dlp not found. Install it (e.g. pipx install yt-dlp)."})

    os.makedirs(OUT_DIR, exist_ok=True)
    cmd = [ytdlp, "--no-playlist", "--newline", "--print", "after_move:filepath",
           "-P", OUT_DIR, "-o", "%(title).150B [%(id)s].%(ext)s",
           *QUALITY_ARGS[quality], "--", url]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    last_file, tail = None, []
    for line in proc.stdout:
        line = line.rstrip()
        m = PROGRESS_RE.search(line)
        if m:
            send({"type": "progress", "percent": float(m.group(1)), "line": line[:200]})
        elif line.startswith(OUT_DIR):
            last_file = line
        else:
            tail.append(line)
            tail = tail[-5:]
    code = proc.wait()
    if code == 0:
        send({"type": "done", "file": last_file})
    else:
        send({"type": "error", "message": " | ".join(tail) or f"yt-dlp exited with {code}"})


def main():
    msg = read_message()
    if msg and msg.get("action") == "download":
        download(msg)


if __name__ == "__main__":
    main()
