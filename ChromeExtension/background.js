// Bridges the popup to the native yt-dlp helper and keeps progress in
// chrome.storage.session so the popup can show it even after being closed.
importScripts("common.js"); // defines HOST
let port = null;

function setStatus(status) {
  chrome.storage.session.set({ status });
  const text =
    status.state === "downloading" ? (status.percent == null ? "…" : `${Math.round(status.percent)}`) :
    status.state === "done" ? "OK" :
    status.state === "error" ? "!" : "";
  chrome.action.setBadgeText({ text });
}

function startDownload({ url, quality }) {
  if (port) return { ok: false, error: "A download is already running." };

  setStatus({ state: "downloading", percent: 0, message: "Starting…" });
  port = chrome.runtime.connectNative(HOST);

  port.onMessage.addListener((msg) => {
    if (msg.type === "progress") {
      setStatus({ state: "downloading", percent: msg.percent, message: msg.line });
    } else if (msg.type === "done") {
      setStatus({ state: "done", percent: 100, message: msg.file || "Saved.", file: msg.file });
    } else if (msg.type === "error") {
      setStatus({ state: "error", message: msg.message });
    }
  });

  port.onDisconnect.addListener(() => {
    const err = chrome.runtime.lastError;
    chrome.storage.session.get("status", ({ status }) => {
      if (status && status.state === "downloading") {
        setStatus({
          state: "error",
          message: err
            ? `Native helper not reachable: ${err.message}. Open the extension's setup page to install the helper.`
            : "Helper exited unexpectedly.",
        });
      }
    });
    port = null;
  });

  port.postMessage({ action: "download", url, quality });
  return { ok: true };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === "download") sendResponse(startDownload(msg));
  if (msg.type === "clear" && !port) {
    chrome.storage.session.remove("status");
    chrome.action.setBadgeText({ text: "" });
  }
  return false;
});

// First install: open the setup page that installs the native helper.
chrome.runtime.onInstalled.addListener(({ reason }) => {
  if (reason === "install") chrome.tabs.create({ url: chrome.runtime.getURL("setup.html") });
});
