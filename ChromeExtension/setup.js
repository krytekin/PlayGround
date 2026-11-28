const $ = (id) => document.getElementById(id);
let os = "unix"; // "win" or "unix" (macOS and Linux share one installer)
let lastKey = "";

function toBase64(text) {
  const bytes = new TextEncoder().encode(text);
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}

async function buildInstaller() {
  const template = os === "win" ? "installers/windows.bat" : "installers/unix.sh";
  const [host, tpl] = await Promise.all([
    fetch(chrome.runtime.getURL("native/host.py")).then((r) => r.text()),
    fetch(chrome.runtime.getURL(template)).then((r) => r.text()),
  ]);
  let out = tpl
    .replace("@@EXT_ID@@", () => chrome.runtime.id)
    .replace("@@HOST_B64@@", () => toBase64(host));
  if (os === "win") out = out.replace(/\r?\n/g, "\r\n"); // cmd.exe wants CRLF
  return out;
}

function setOs(next) {
  os = next;
  document.querySelectorAll("#os-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.os === os)));
  $("run-win").hidden = os !== "win";
  $("run-unix").hidden = os === "win";
}

document.querySelectorAll("#os-seg button").forEach((b) => b.addEventListener("click", () => setOs(b.dataset.os)));

$("download").addEventListener("click", async () => {
  const text = await buildInstaller();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "application/octet-stream" }));
  a.download = os === "win" ? "install-ytdlp-helper.bat" : "install-ytdlp-helper.sh";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
});

$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("cmd").textContent);
    $("copy").textContent = "Copied";
    setTimeout(() => ($("copy").textContent = "Copy"), 1500);
  } catch { /* clipboard unavailable: user can select the text */ }
});

$("openyt").addEventListener("click", () => chrome.tabs.create({ url: "https://www.youtube.com/" }));

function checkRow(kind, text, detail) {
  const li = document.createElement("li");
  li.className = kind;
  const dot = document.createElement("span");
  dot.className = "dot";
  dot.textContent = kind === "ok" ? "✓" : kind === "warn" ? "!" : "×";
  const label = document.createElement("span");
  label.textContent = text;
  li.append(dot, label);
  if (detail) {
    const d = document.createElement("span");
    d.className = "detail";
    d.textContent = detail;
    li.append(d);
  }
  return li;
}

function setStatus(state, title, desc) {
  $("status-card").dataset.state = state;
  $("status-title").textContent = title;
  $("status-desc").textContent = desc;
}

async function refresh() {
  const res = await pingHelper();
  const ok = helperOk(res);
  // Only touch the DOM when something changed, so the page doesn't flicker while polling.
  const key = JSON.stringify([!!res, ok, res && res.ytdlp, res && res.ffmpeg, res && res.version]);
  if (key === lastKey) return;
  lastKey = key;

  $("install").hidden = ok;
  $("ready").hidden = !ok;
  if (ok) {
    setStatus("ready", "Helper installed", "Everything the extension needs is in place.");
    const list = $("tools");
    list.replaceChildren(
      checkRow("ok", "Download helper", `v${res.version}`),
      res.ytdlp ? checkRow("ok", "yt-dlp") : checkRow("err", "yt-dlp not found", "run the installer again"),
      res.ffmpeg ? checkRow("ok", "ffmpeg") : checkRow("warn", "ffmpeg not found", "needed for HD merging and MP3"),
    );
  } else if (res) {
    setStatus("outdated", "Helper update available", "Download and run the installer again to update it. Your downloads are unaffected.");
    $("download-label").textContent = "Download updated installer";
  } else {
    setStatus("missing", "Helper not installed", "Follow the steps below. It takes about a minute.");
    $("download-label").textContent = "Download installer";
  }
}

(async () => {
  const { os: platform } = await chrome.runtime.getPlatformInfo();
  setOs(platform === "win" ? "win" : "unix");
  $("extid").textContent = chrome.runtime.id;
  await refresh();
  setInterval(refresh, 2000);
})();
