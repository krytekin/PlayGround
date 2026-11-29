#!/usr/bin/env python3
"""Native messaging host: receives requests from the extension and runs yt-dlp."""
import json
import os
import time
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
HOST_VERSION = 4  # bump when the extension needs a newer helper (see REQUIRED_HELPER_VERSION in common.js)

# Machine-readable progress lines (yt-dlp's default progress output is suppressed by --print).
DOWNLOAD_TEMPLATE = ("download:YTB|%(info.format_id)s|%(info.vcodec)s|%(info.acodec)s|"
                     "%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|"
                     "%(progress.fragment_index)s|%(progress.fragment_count)s|%(progress.speed)s|%(progress.eta)s")
POSTPROCESS_TEMPLATE = "postprocess:YTP|%(progress.status)s|%(progress.postprocessor)s"
# Printed once before downloading: the size of each stream, in download order (NA when unknown).
SIZES_PRINT = ("before_dl:YTS|%(requested_formats.0.filesize,requested_formats.0.filesize_approx,filesize,filesize_approx)s|"
               "%(requested_formats.1.filesize,requested_formats.1.filesize_approx)s")
LOG_FILE = os.path.join(HERE, "last-download.log")
FILE_MARKER = "YTB_FILE:"
PP_LABELS = {
    "Merger": "Merging video and audio…",
    "ExtractAudio": "Converting to mp3…",
    "MoveFiles": "Finishing…",
}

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
    send({"type": "pong", "version": HOST_VERSION, "ytdlp": bool(find_tool("yt-dlp")), "ffmpeg": bool(find_tool("ffmpeg"))})


def num(text):
    try:
        return float(text)
    except ValueError:  # yt-dlp prints "NA" for unknown values
        return None


def human_rate(bytes_per_s):
    if bytes_per_s is None:
        return ""
    return f" · {bytes_per_s / 1048576:.1f} MiB/s"


def human_eta(seconds):
    if seconds is None:
        return ""
    seconds = int(seconds)
    return f" · ETA {seconds // 60}:{seconds % 60:02d}"


class Progress:
    """Turns yt-dlp's per-stream progress into one overall percentage that never moves backwards."""

    def __init__(self, audio_only):
        self.audio_only = audio_only
        self.streams = []    # format ids in order of first appearance
        self.sizes = []      # stream sizes from the before_dl line, in download order
        self.overall = 0.0
        self.last_sent = 0.0
        self.last_stream = None

    def sizes_line(self, parts):
        self.sizes = [num(p) for p in parts]

    def weights(self, expected):
        """Share of the overall bar each stream gets: by real size when known, else a typical split."""
        if expected == 1:
            return [1.0]
        sizes = self.sizes[:expected]
        if len(sizes) == expected and all(sizes):
            total = sum(sizes)
            return [x / total for x in sizes]
        return [0.9, 0.1] if expected == 2 else [1.0 / expected] * expected

    def download_line(self, parts):
        fid, vcodec, acodec = parts[0], parts[1], parts[2]
        done, total, estimate = num(parts[3]), num(parts[4]), num(parts[5])
        frag_i, frag_n = num(parts[6]), num(parts[7])
        speed, eta = num(parts[8]), num(parts[9])

        if fid not in self.streams:
            self.streams.append(fid)
        idx = self.streams.index(fid)
        # A video-only stream means an audio stream follows (merge); otherwise this is the only one.
        complete = vcodec != "none" and acodec != "none"
        expected = max(1 if (self.audio_only or complete) else 2, len(self.streams))

        # Prefer exact numbers. Byte estimates for fragmented streams are wildly off early on
        # (extrapolated from the first tiny fragments), so they are the last resort.
        if total and done is not None:
            frac = done / total
        elif frag_n and frag_i is not None:
            frac = frag_i / frag_n
        elif estimate and done is not None:
            frac = min(done / estimate, 0.99)
        else:
            frac = None

        if expected == 1:
            label = "Downloading"
        else:
            kind = "video" if acodec == "none" else "audio" if vcodec == "none" else "stream"
            label = f"Downloading {kind} ({idx + 1}/{expected})"
        if frac is None:
            message = f"{label}…"
        else:
            frac = min(max(frac, 0.0), 1.0)
            message = f"{label} {frac * 100:.0f}%"
            w = self.weights(expected)
            reached = (sum(w[:idx]) + w[idx] * frac) * 100
            self.overall = max(self.overall, min(99.0, reached))
        message += human_rate(speed) + human_eta(eta)

        # Throttle updates, but always send the first update of each stream.
        now = time.monotonic()
        if idx != self.last_stream or now - self.last_sent >= 0.25:
            self.last_stream, self.last_sent = idx, now
            send({"type": "progress", "percent": self.overall, "line": message})

    def postprocess_line(self, parts):
        status, pp = parts[0], parts[1]
        if status == "started":
            send({"type": "progress", "percent": None, "line": PP_LABELS.get(pp, f"Processing ({pp})…")})


def open_log(cmd):
    """Per-download debug log next to the helper (overwritten each time). Never fatal."""
    try:
        log = open(LOG_FILE, "w", encoding="utf-8")
        log.write("command: " + " ".join(cmd) + "\n")
        return log
    except OSError:
        return None


def reveal(msg):
    """Open the download folder (selecting the file where the OS supports it). Only paths inside OUT_DIR."""
    root = os.path.realpath(OUT_DIR)
    path = os.path.realpath(msg.get("path") or root)
    try:
        inside = os.path.commonpath([root, path]) == root
    except ValueError:  # e.g. a different drive on Windows
        inside = False
    if not inside:
        return send({"type": "error", "message": "Path is outside the download folder."})
    if not os.path.exists(path):
        path = root
    os.makedirs(root, exist_ok=True)
    quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if sys.platform == "win32":
        cmd = ["explorer", "/select,", path] if os.path.isfile(path) else ["explorer", path]
    elif sys.platform == "darwin":
        cmd = ["open", "-R", path] if os.path.isfile(path) else ["open", path]
    else:
        cmd = ["xdg-open", os.path.dirname(path) if os.path.isfile(path) else path]
    try:
        subprocess.Popen(cmd, **quiet)
    except OSError as e:
        return send({"type": "error", "message": f"Could not open the folder: {e}"})
    send({"type": "revealed"})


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
    # --print implies --quiet (which hides progress), so --no-quiet is required.
    cmd = [ytdlp, "--no-playlist", "--newline", "--no-quiet", "--no-warnings",
           "--print", f"after_move:{FILE_MARKER}%(filepath)s",
           "--print", SIZES_PRINT,
           "--progress-template", DOWNLOAD_TEMPLATE,
           "--progress-template", POSTPROCESS_TEMPLATE,
           "-P", OUT_DIR, "-o", "%(title).150B [%(id)s].%(ext)s",
           *QUALITY_ARGS[quality], "--", url]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", bufsize=1,
                            env={**os.environ, "PATH": tool_path(), "PYTHONIOENCODING": "utf-8"},
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    progress = Progress(audio_only=(quality == "audio"))
    last_file, tail = None, []
    log = open_log(cmd)
    seen = 0
    for line in proc.stdout:
        line = line.rstrip()
        seen += line.startswith("YTB|")
        # Keep the log small: all normal lines, but only a sample of the progress lines.
        if log and (not line.startswith("YTB|") or seen <= 40 or seen % 25 == 0):
            log.write(line + "\n")
        if line.startswith("YTS|"):
            progress.sizes_line(line.split("|")[1:])
        elif line.startswith("YTB|"):
            progress.download_line(line.split("|")[1:])
        elif line.startswith("YTP|"):
            progress.postprocess_line(line.split("|")[1:])
        elif line.startswith(FILE_MARKER):
            last_file = line[len(FILE_MARKER):]
        elif line:
            tail.append(line)
            tail = tail[-5:]
    code = proc.wait()
    if log:
        log.write(f"exit code {code}\n")
        log.close()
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
    elif msg.get("action") == "reveal":
        reveal(msg)


if __name__ == "__main__":
    main()
