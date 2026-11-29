# PlayGround

A personal sandbox repository. Its main project is **YT Downloader**, a Chrome (Manifest V3)
extension that downloads the YouTube video in the active tab by handing it to a locally installed
[`yt-dlp`](https://github.com/yt-dlp/yt-dlp) through a small Python native-messaging helper.

- Install and usage guide: [ChromeExtension/README.md](ChromeExtension/README.md)
- Supported browsers: Chrome, Edge, Brave, Chromium, Opera (Chromium-based)
- Supported platforms: Windows, macOS, Linux

> YouTube's Terms of Service restrict downloading. Only download content you own or have
> permission to save.

---

## Repository layout

```
PlayGround/
├── README.md                     ← this file (overview, architecture, system design)
└── ChromeExtension/
    ├── manifest.json             MV3 manifest: permissions, popup, service worker
    ├── background.js             Service worker: owns the native port and download state
    ├── common.js                 Shared constants and helpers (host name, ping, reveal, version check)
    ├── popup.html / .js / .css   Toolbar popup: video preview, format picker, progress panel
    ├── setup.html / .js / .css   Setup page: generates the installer and detects the helper
    ├── ui.css                    Shared design tokens and components
    ├── icons/                    Toolbar and store icons
    ├── native/
    │   └── host.py               Native messaging host: validates input, runs yt-dlp, reports progress
    └── installers/
        ├── windows.bat           Installer template (batch + embedded PowerShell)
        └── unix.sh               Installer template for macOS and Linux
```

---

## Architecture

The system has two halves that run in different trust zones and talk only through Chrome's
[native messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)
channel.

```mermaid
flowchart LR
    subgraph Browser["Browser (sandboxed)"]
        Popup["Popup<br/>popup.js"]
        Setup["Setup page<br/>setup.js"]
        SW["Service worker<br/>background.js"]
        Store[("chrome.storage<br/>session: status<br/>local: quality")]
    end

    subgraph OS["User's machine (native)"]
        Host["Native host<br/>host.py"]
        YTDLP["yt-dlp"]
        FFMPEG["ffmpeg"]
        FS[("~/Downloads/YouTube")]
        Reg["Native host manifest<br/>(registry / NativeMessagingHosts)"]
    end

    Popup -- "runtime.sendMessage<br/>download / clear" --> SW
    Popup -- "sendNativeMessage<br/>ping / reveal" --> Host
    Setup -- "sendNativeMessage<br/>ping (every 2 s)" --> Host
    SW -- "connectNative<br/>long-lived port" --> Host
    SW -- "writes status" --> Store
    Store -- "onChanged" --> Popup
    Host -- "subprocess" --> YTDLP
    YTDLP --> FFMPEG
    YTDLP --> FS
    Reg -. "tells Chrome where host.py is<br/>and which extension may call it" .-> Host
```

### Components

| Component | File(s) | Responsibility |
|---|---|---|
| **Popup** | `popup.*` | Detects whether the active tab is a YouTube video (`/watch`, `/shorts/`, `youtu.be`), shows title and thumbnail, lets the user pick a format, starts the download and renders live status. Remembers the last format in `chrome.storage.local`. |
| **Service worker** | `background.js` | Single owner of the long-lived native port. Enforces one download at a time, translates helper messages into a `status` object in `chrome.storage.session`, and mirrors progress onto the toolbar badge. Opens the setup page on first install. |
| **Shared helpers** | `common.js` | Host name `com.playground.ytdlp_bridge`, `pingHelper()`, `revealInFolder()`, and the helper version gate (`REQUIRED_HELPER_VERSION`). Loaded by the popup, setup page and (via `importScripts`) the worker. |
| **Setup page** | `setup.*` | Builds an installer for the current OS by filling a template with the extension ID and the base64-encoded `host.py`, offers it as a download, and polls the helper every 2 s until it answers with a compatible version. |
| **Installers** | `installers/*` | Copy the helper to a per-user folder, fetch `yt-dlp` from its official GitHub releases, install Python/ffmpeg where possible, and register the native host manifest for each detected browser, restricted to this extension's ID. |
| **Native host** | `native/host.py` | Reads one length-prefixed JSON request from stdin, validates it, runs `yt-dlp` with a fixed argument list, parses its machine-readable progress output and streams progress/done/error messages back on stdout. |

### Why a native helper?

Extensions cannot spawn processes or write arbitrary files. Native messaging is the only
supported way for an MV3 extension to run a local program, so the extension stays a thin UI and
all download work happens in `yt-dlp` on the user's machine. The cost is one manual step: the user
must run an installer once, because the browser won't register a native host for an extension.

---

## System design

### 1. Installation and helper discovery

```mermaid
sequenceDiagram
    actor User
    participant Chrome
    participant Setup as Setup page
    participant Inst as Installer (.bat / .sh)
    participant Host as host.py

    User->>Chrome: Load unpacked extension
    Chrome->>Setup: onInstalled → open setup.html
    loop every 2 s
        Setup->>Host: sendNativeMessage {action: "ping"}
        Host--xSetup: not registered yet
    end
    User->>Setup: Click "Download installer"
    Setup->>Setup: template + extension ID + base64(host.py)
    Setup-->>User: install-ytdlp-helper.bat / .sh
    User->>Inst: Run
    Inst->>Inst: write host.py, fetch yt-dlp, (install Python/ffmpeg)
    Inst->>Inst: register manifest with allowed_origins = this extension
    Setup->>Host: ping
    Host-->>Setup: {type: "pong", version, ytdlp, ffmpeg}
    Setup-->>User: "Helper installed ✓" + tool checklist
```

Key points:

- **Self-contained installer.** `host.py` is embedded in the installer as base64, so the installer
  never needs the repository and always matches the loaded extension version.
- **Per-user, no admin rights.** Files go to `%LOCALAPPDATA%\YtDlpBridge` or
  `~/.local/share/ytdlp-bridge`; registration uses `HKCU` keys or the per-user
  `NativeMessagingHosts` folders.
- **Windows launcher.** Chrome on Windows can't execute a `.py` file directly, so the manifest
  points to `host.bat`, which finds `py`/`python` and runs `host.py`. The host switches stdin/stdout
  to binary mode so newline translation doesn't corrupt the length-prefixed frames.

### 2. Download flow

```mermaid
sequenceDiagram
    actor User
    participant Popup
    participant SW as Service worker
    participant Store as storage.session
    participant Host as host.py
    participant Y as yt-dlp

    User->>Popup: Pick format, click Download
    Popup->>SW: {type: "download", url, quality}
    SW->>SW: reject if a port is already open
    SW->>Host: connectNative + {action: "download", url, quality}
    Host->>Host: validate URL host + quality key
    Host->>Y: spawn with fixed args, "--", url
    loop each output line
        Y-->>Host: YTS| sizes / YTB| progress / YTP| postprocess
        Host-->>SW: {type: "progress", percent, line} (≤ 4/s)
        SW->>Store: status = downloading
        Store-->>Popup: onChanged → progress bar
    end
    Y-->>Host: YTB_FILE:<path>, exit 0
    Host-->>SW: {type: "done", file}
    SW->>Store: status = done (+ badge "OK")
    User->>Popup: Show in folder
    Popup->>Host: sendNativeMessage {action: "reveal", path}
```

State lives in `chrome.storage.session`, not in the popup, so the popup can be closed and
reopened at any time and still shows the current download. The toolbar badge shows the
percentage, `OK` or `!` when the popup is closed.

### 3. Native messaging protocol

Each frame is a 4-byte little-endian length followed by UTF-8 JSON (the Chrome native messaging
format). The host handles one request per process.

| Request (`action`) | Fields | Response(s) |
|---|---|---|
| `ping` | – | `{type: "pong", version, ytdlp: bool, ffmpeg: bool}` |
| `download` | `url`, `quality` ∈ `best`, `1080`, `720`, `480`, `audio` | Stream of `{type: "progress", percent, line}`, then `{type: "done", file}` or `{type: "error", message}` |
| `reveal` | `path` | `{type: "revealed"}` or `{type: "error", message}` |

**Versioning.** `HOST_VERSION` in `host.py` and `REQUIRED_HELPER_VERSION` in `common.js` are bumped
together when the protocol changes. An installed helper keeps its old copy until the installer is
re-run, so the popup and setup page show "needs an update" when `pong.version` is too low.

### 4. Progress reporting

`yt-dlp`'s human-readable progress is unreliable to parse, so the host passes custom templates
(`--progress-template`, `--print`) that emit pipe-delimited lines:

- `YTS|…` — before download: the expected size of each stream (video, audio).
- `YTB|…` — per update: format ID, codecs, downloaded/total/estimated bytes, fragment index/count,
  speed, ETA.
- `YTP|…` — post-processing stage (merge, mp3 conversion, move).
- `YTB_FILE:<path>` — final file path after moving.

The `Progress` class turns these into a single overall percentage:

1. **Stream weighting.** Separate video and audio streams each get a share of the bar,
   proportional to their real sizes when known, otherwise a 90/10 split.
2. **Best available signal.** Exact bytes first, then fragment counts, and only then byte
   estimates (which are badly wrong early in fragmented streams).
3. **Monotonic.** The overall value never moves backwards and caps at 99 % until `done`.
4. **Throttled.** At most one update per 250 ms, but always the first update of each new stream.

Post-processing stages report `percent: null`, which the popup shows as an indeterminate bar.

### 5. Security model

The native host runs with the user's privileges, so it treats every request as untrusted:

- **Caller restriction.** The host manifest's `allowed_origins` lists only this extension's ID;
  web pages and other extensions can't reach it.
- **URL allow-list.** Only `https` URLs whose host is `youtube.com`, `www.`/`m.`/`music.youtube.com`
  or `youtu.be` are accepted.
- **No argument injection.** The format choice is a key into a fixed `QUALITY_ARGS` table, and the
  URL is passed after `--`, so nothing from the request can become a `yt-dlp` option.
- **No shell.** `yt-dlp` is spawned with an argument list (`subprocess.Popen`), never through a shell.
- **Fixed output location.** Files are always written under `~/Downloads/YouTube` with a
  length-limited name template.
- **Minimal extension permissions.** `activeTab`, `nativeMessaging` and `storage` only; no host
  permissions or content scripts.

### 6. Failure handling

| Failure | Detected by | What the user sees |
|---|---|---|
| Helper not installed / wrong ID | `ping` gets no reply; port disconnects with `lastError` | Popup notice and **Open setup** button |
| Helper too old | `pong.version < REQUIRED_HELPER_VERSION` | "needs an update" in popup and setup page |
| `yt-dlp` missing | `find_tool()` in host | Error asking to re-run the installer |
| `ffmpeg` missing | `pong.ffmpeg == false` | Warning on setup page (needed for HD merge and MP3) |
| `yt-dlp` fails | Non-zero exit code | Last 5 output lines shown as the error |
| Second download while one runs | Open port in service worker | "A download is already running." |

For debugging, the host writes the command line, a sample of progress lines and the exit code to
`native/last-download.log` next to the installed `host.py` (overwritten on each download).

---

## Development

1. Open `chrome://extensions`, enable **Developer mode**, click **Load unpacked** and select
   `ChromeExtension/`.
2. Follow the setup tab to install the helper.
3. After changing extension files, click **Reload** on the extension card.
4. After changing `native/host.py`, download and run the installer again from the setup page:
   the installed copy only changes when you do. Bump `HOST_VERSION` and
   `REQUIRED_HELPER_VERSION` together if the protocol changed.

There is no build step and no test suite; the extension is plain HTML, CSS and JavaScript.
