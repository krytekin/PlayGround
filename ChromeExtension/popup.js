const $ = (id) => document.getElementById(id);
let videoUrl = null;
let helperReady = false;
let current = null; // latest status

function parseVideo(u) {
  try {
    const url = new URL(u);
    const host = url.hostname.replace(/^www\.|^m\./, "");
    if (host === "youtu.be") return url.pathname.length > 1 ? url.pathname.slice(1) : null;
    if (host !== "youtube.com") return null;
    if (url.pathname === "/watch") return url.searchParams.get("v");
    if (url.pathname.startsWith("/shorts/")) return url.pathname.split("/")[2] || null;
  } catch { /* not a URL */ }
  return null;
}

const basename = (p) => (p || "").split(/[\\/]/).pop();

function setBar(percent) {
  const bar = $("bar");
  bar.classList.toggle("indeterminate", percent == null);
  bar.firstElementChild.style.width = percent == null ? "" : `${percent}%`;
}

function render(status) {
  current = status || null;
  const busy = !!status && status.state === "downloading";
  $("download").disabled = busy || !videoUrl || !helperReady;
  document.querySelectorAll('input[name="quality"]').forEach((i) => (i.disabled = busy));

  $("panel").hidden = !status;
  if (!status) return;
  $("panel").dataset.state = status.state;
  $("reveal").hidden = status.state !== "done" || !status.file;
  $("fixsetup").hidden = !(status.state === "error" && /helper|native|installer/i.test(status.message || ""));

  if (status.state === "downloading") {
    setBar(status.percent);
    $("panel-title").textContent = status.percent == null ? "Working…" : `Downloading ${Math.round(status.percent)}%`;
    $("panel-msg").textContent = status.message || "";
  } else if (status.state === "done") {
    $("panel-title").textContent = "Download complete";
    $("panel-msg").textContent = basename(status.file) || "Saved.";
  } else {
    $("panel-title").textContent = "Something went wrong";
    $("panel-msg").textContent = status.message || "";
  }
}

const openSetup = () => chrome.tabs.create({ url: chrome.runtime.getURL("setup.html") });
$("gear").addEventListener("click", openSetup);
$("opensetup").addEventListener("click", openSetup);
$("fixsetup").addEventListener("click", openSetup);

$("dismiss").addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "clear" });
  render(null);
});

$("reveal").addEventListener("click", async () => {
  const res = await revealInFolder(current && current.file);
  if (!res.ok) {
    $("panel-msg").textContent = res.needsUpdate
      ? "Update the helper to enable this: Open setup, then download and run the installer."
      : res.error || "Couldn't open the folder.";
  }
});

$("download").addEventListener("click", async () => {
  const res = await chrome.runtime.sendMessage({
    type: "download", url: videoUrl, quality: document.querySelector('input[name="quality"]:checked').value,
  });
  if (!res.ok) render({ state: "error", message: res.error });
});

document.querySelectorAll('input[name="quality"]').forEach((i) =>
  i.addEventListener("change", () => chrome.storage.local.set({ quality: i.value })));

chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "session" && changes.status) render(changes.status.newValue);
});

(async () => {
  const { quality } = await chrome.storage.local.get("quality");
  const saved = quality && document.querySelector(`input[name="quality"][value="${quality}"]`);
  if (saved) saved.checked = true;

  const helper = await pingHelper();
  helperReady = helperOk(helper);
  $("nohelper").hidden = helperReady;
  if (helper && !helperReady) $("nohelper-msg").textContent = "The download helper needs an update.";

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const id = tab && isYouTube(tab.url) ? parseVideo(tab.url) : null;
  if (id) {
    videoUrl = tab.url;
    $("title").textContent = tab.title.replace(/\s*-\s*YouTube$/, "");
    const img = $("thumb");
    img.onload = () => { img.hidden = false; $("thumb-empty").hidden = true; };
    img.src = `https://i.ytimg.com/vi/${encodeURIComponent(id)}/mqdefault.jpg`;
  } else {
    $("title").textContent = "Open a YouTube video to download it.";
  }
  const { status } = await chrome.storage.session.get("status");
  render(status);
})();

function isYouTube(u) {
  try { return /(^|\.)youtube\.com$|^youtu\.be$/.test(new URL(u).hostname); } catch { return false; }
}
