# YT Downloader (yt-dlp bridge)

Chrome extension (Manifest V3) that downloads the YouTube video in the active tab.
The extension sends the URL to a small native helper (`native/host.py`) that runs
[`yt-dlp`](https://github.com/yt-dlp/yt-dlp). Files are saved to `~/Downloads/YouTube`.

## Setup
1. Install `yt-dlp` (and `ffmpeg` for merging video+audio and mp3): `pipx install yt-dlp`.
2. `chrome://extensions` → enable **Developer mode** → **Load unpacked** → select this folder.
3. Copy the extension's ID from that page, then register the helper:
   ```bash
   ./native/install.sh <extension-id>
   ```
4. Open a YouTube video, click the extension, choose a format, press **Download**.

Linux and macOS are covered by `install.sh`; Windows needs a registry entry for the host
(`HKCU\Software\Google\Chrome\NativeMessagingHosts\com.playground.ytdlp_bridge`) and a `.bat` wrapper for `host.py`.

## Notes
- The helper only accepts `https` URLs on youtube.com / youtu.be, passes them after `--`, and maps
  the format choice to fixed yt-dlp arguments, so the page can't inject options.
- YouTube's Terms of Service restrict downloading; use this for content you own or have permission to save.
- This extension is not suitable for the Chrome Web Store; load it unpacked.
