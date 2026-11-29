# YT Downloader (yt-dlp bridge)

Chrome extension (Manifest V3) that downloads the YouTube video in the active tab.
The extension sends the URL to a small native helper (`native/host.py`) that runs
[`yt-dlp`](https://github.com/yt-dlp/yt-dlp). Files are saved to `~/Downloads/YouTube`.

## Install
1. Open `chrome://extensions`, enable **Developer mode**, click **Load unpacked** and select this folder.
2. A **setup tab opens automatically**. Click **Download installer** and run the file:
   - Windows: open `install-ytdlp-helper.bat` (Chrome/SmartScreen may ask you to confirm).
   - macOS / Linux: `bash ~/Downloads/install-ytdlp-helper.sh`
3. The setup tab detects the helper by itself and shows **Helper installed ✓**. Done.

Chrome does not let an extension install programs or register native helpers on its own, so step 2
is the one unavoidable manual action. The installer is generated for this extension's ID, so there is
nothing to copy or type. If you move/reload the extension and its ID changes, re-run the installer
from the setup page (reachable from the popup's **Open setup** button).

### What the installer does
- Copies `host.py` to `%LOCALAPPDATA%\YtDlpBridge` (Windows) or `~/.local/share/ytdlp-bridge` (macOS/Linux).
- Downloads `yt-dlp` from its official GitHub releases if it isn't already installed.
- Installs Python and ffmpeg via `winget` on Windows if missing; on macOS/Linux it requires `python3`
  and tells you how to install ffmpeg.
- Registers the helper for Chrome (and Edge/Brave/Opera/Chromium when present), allowed for this extension only.

## Using it
Open a YouTube video, click the toolbar icon, pick a format (Best, 1080p, 720p, 480p or MP3) and press
**Download**. The popup shows live progress; when it finishes, **Show in folder** opens the download
location (the file is selected in Explorer/Finder where the OS supports it). Your last format choice is remembered.

## Updating
After pulling a new version, reload the extension in `chrome://extensions`. If the popup says
"The download helper needs an update", open the setup page and run the installer again; the helper
copy on your machine only changes when you do.

## Opera
Load the extension the same way in `opera://extensions` (Developer mode, **Load unpacked**). The Linux and macOS
installer registers Opera's native messaging folder when Opera is installed. On Windows the installer writes both the
Chromium and Opera registry keys because it's unverified which one Opera reads; if the setup tab still says
"Helper not installed" after running the installer and restarting Opera, please report it.

## Notes
- The helper only accepts `https` URLs on youtube.com / youtu.be, passes them after `--`, and maps
  the format choice to fixed yt-dlp arguments, so a web page can't inject options.
- If Python was just installed by the Windows installer and the setup tab still says "not installed",
  restart Chrome.
- YouTube's Terms of Service restrict downloading; use this for content you own or have permission to save.
- This extension is not suitable for the Chrome Web Store; load it unpacked.
