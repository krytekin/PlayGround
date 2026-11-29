// Shared by the popup, setup page and (via importScripts) the background worker.
const HOST = "com.playground.ytdlp_bridge";

// Resolves to {ytdlp, ffmpeg} when the native helper answers, or null when it isn't installed.
function pingHelper() {
  return new Promise((resolve) => {
    chrome.runtime.sendNativeMessage(HOST, { action: "ping" }, (res) => {
      if (chrome.runtime.lastError || !res) resolve(null);
      else resolve(res);
    });
  });
}

// Opens the folder containing a downloaded file (needs helper v3+; older helpers exit without replying).
function revealInFolder(path) {
  return new Promise((resolve) => {
    chrome.runtime.sendNativeMessage(HOST, { action: "reveal", path }, (res) => {
      if (chrome.runtime.lastError || !res) resolve({ ok: false, needsUpdate: true });
      else if (res.type === "revealed") resolve({ ok: true });
      else resolve({ ok: false, error: res.message });
    });
  });
}

// Bump together with HOST_VERSION in native/host.py when the helper protocol changes.
const REQUIRED_HELPER_VERSION = 4;
const helperOk = (res) => !!res && (res.version || 0) >= REQUIRED_HELPER_VERSION;
