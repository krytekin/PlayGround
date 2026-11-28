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

// Bump together with HOST_VERSION in native/host.py when the helper protocol changes.
const REQUIRED_HELPER_VERSION = 2;
const helperOk = (res) => !!res && (res.version || 0) >= REQUIRED_HELPER_VERSION;
