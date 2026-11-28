#!/usr/bin/env python3
"""Native messaging host: receives requests from the extension and runs yt-dlp."""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.expanduser("~/Downloads/YouTube")
ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
EXTRA_PATHS = ["~/.local/bin", "/usr/local/bin", "/opt/homebrew/bin", "/usr/bin"]
if sys.platform == "win32":
    EXTRA_PATHS.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Links"))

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


def tool_path():
    """PATH used to find yt-dlp/ffmpeg: this folder first, then the system PATH and common spots."""
    parts = [HERE] + os.environ.get("PATH", "").split(os.pathsep) + [os.path.expanduser(p) for p in EXTRA_PATHS]
    return os.pathsep.join(p for p in parts if p)


def find_tool(name):
    return shutil.which(name, path=tool_path())


def ping():
    send({"type": "pong", "ytdlp": bool(find_tool("yt-dlp")), "ffmpeg": bool(find_tool("ffmpeg"))})


def download(msg):
    url, quality = msg.get("url", ""), msg.get("quality", "best")
    if not valid_url(url):
        return send({"type": "error", "message": "Not a valid YouTube URL."})
    if quality not in QUALITY_ARGS:
        return send({"type": "error", "message": "Unknown format."})
    ytdlp = find_tool("yt-dlp")
    if not ytdlp:
        return send({"type": "error", "message": "yt-dlp not found. Re-run the installer from the extension's setup page."})

    os.makedirs(OUT_DIR, exist_ok=True)
    cmd = [ytdlp, "--no-playlist", "--newline", "--print", "after_move:filepath",
           "-P", OUT_DIR, "-o", "%(title).150B [%(id)s].%(ext)s",
           *QUALITY_ARGS[quality], "--", url]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1, env={**os.environ, "PATH": tool_path()},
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
    if not msg:
        return
    if msg.get("action") == "ping":
        ping()
    elif msg.get("action") == "download":
        download(msg)


if __name__ == "__main__":
    main()
