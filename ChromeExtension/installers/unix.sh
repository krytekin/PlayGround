#!/usr/bin/env bash
# Installs the YT Downloader helper for Chrome/Chromium/Edge/Brave/Opera on Linux and macOS.
set -euo pipefail

EXT_ID='@@EXT_ID@@'
NAME='com.playground.ytdlp_bridge'
DIR="$HOME/.local/share/ytdlp-bridge"

command -v python3 >/dev/null || { echo "python3 is required. Install it first (e.g. 'sudo apt install python3' or 'brew install python')." >&2; exit 1; }

echo "[1/4] Writing helper to $DIR"
mkdir -p "$DIR"
cat > "$DIR/host.b64" <<'B64'
@@HOST_B64@@
B64
python3 -c "import base64,sys;sys.stdout.buffer.write(base64.b64decode(open(sys.argv[1]).read()))" "$DIR/host.b64" > "$DIR/host.py"
rm -f "$DIR/host.b64"
chmod +x "$DIR/host.py"

echo "[2/4] Checking yt-dlp"
if ! command -v yt-dlp >/dev/null && [ ! -x "$DIR/yt-dlp" ]; then
  case "$(uname -s)-$(uname -m)" in
    Darwin-*) asset=yt-dlp_macos ;;
    Linux-aarch64|Linux-arm64) asset=yt-dlp_linux_aarch64 ;;
    *) asset=yt-dlp_linux ;;
  esac
  curl -fL "https://github.com/yt-dlp/yt-dlp/releases/latest/download/$asset" -o "$DIR/yt-dlp"
  chmod +x "$DIR/yt-dlp"
fi

echo "[3/4] Checking ffmpeg (needed to merge video+audio and for mp3)"
command -v ffmpeg >/dev/null || echo "  ffmpeg not found. Install it: 'sudo apt install ffmpeg' or 'brew install ffmpeg'."

echo "[4/4] Registering with browsers"
if [ "$(uname -s)" = Darwin ]; then
  base="$HOME/Library/Application Support"
  browsers=("Google/Chrome" "Chromium" "Microsoft Edge" "BraveSoftware/Brave-Browser" "com.operasoftware.Opera")
else
  base="$HOME/.config"
  browsers=("google-chrome" "chromium" "microsoft-edge" "BraveSoftware/Brave-Browser" "opera")
fi
for b in "${browsers[@]}"; do
  # Always register Chrome (first entry); others only if that browser has a profile folder.
  if [ "$b" = "${browsers[0]}" ] || [ -d "$base/$b" ]; then
    d="$base/$b/NativeMessagingHosts"
    mkdir -p "$d"
    cat > "$d/$NAME.json" <<JSON
{
  "name": "$NAME",
  "description": "yt-dlp bridge for the YT Downloader extension",
  "path": "$DIR/host.py",
  "type": "stdio",
  "allowed_origins": ["chrome-extension://$EXT_ID/"]
}
JSON
    echo "  registered: $d/$NAME.json"
  fi
done
echo "Done. Go back to the extension setup tab - it will detect the helper automatically."
