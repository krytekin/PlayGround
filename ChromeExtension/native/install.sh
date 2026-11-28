#!/usr/bin/env bash
# Registers the native messaging host for Chrome/Chromium on Linux and macOS.
# Usage: ./install.sh <extension-id>
set -euo pipefail

EXT_ID="${1:?Usage: $0 <extension-id>  (see chrome://extensions)}"
NAME="com.playground.ytdlp_bridge"
HERE="$(cd "$(dirname "$0")" && pwd)"
chmod +x "$HERE/host.py"

if [[ "$OSTYPE" == darwin* ]]; then
  DIRS=("$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts"
        "$HOME/Library/Application Support/Chromium/NativeMessagingHosts")
else
  DIRS=("$HOME/.config/google-chrome/NativeMessagingHosts"
        "$HOME/.config/chromium/NativeMessagingHosts")
fi

for d in "${DIRS[@]}"; do
  mkdir -p "$d"
  cat > "$d/$NAME.json" <<JSON
{
  "name": "$NAME",
  "description": "yt-dlp bridge for the YT Downloader extension",
  "path": "$HERE/host.py",
  "type": "stdio",
  "allowed_origins": ["chrome-extension://$EXT_ID/"]
}
JSON
  echo "Installed: $d/$NAME.json"
done
command -v yt-dlp >/dev/null || echo "Note: yt-dlp not found on PATH. Install it, e.g. 'pipx install yt-dlp'. ffmpeg is needed for merging and mp3."
