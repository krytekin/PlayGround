const $ = (id) => document.getElementById(id);
let videoUrl = null;
let helperReady = false;

function isYouTubeVideo(u) {
  try {
    const url = new URL(u);
    const host = url.hostname.replace(/^www\.|^m\./, "");
    if (host === "youtu.be") return url.pathname.length > 1;
    if (host !== "youtube.com") return false;
    return (url.pathname === "/watch" && url.searchParams.has("v")) ||
           url.pathname.startsWith("/shorts/");
  } catch { return false; }
}

function render(status) {
  const busy = status && status.state === "downloading";
  $("bar").hidden = !busy;
  if (status) {
    if (status.percent == null) $("bar").removeAttribute("value"); // indeterminate (merging, unknown size)
    else $("bar").value = status.percent;
    $("status").textContent =
      status.state === "done" ? `Done: ${status.message}` :
      status.state === "error" ? `Error: ${status.message}` :
      status.message || "";
  }
  $("download").disabled = busy || !videoUrl || !helperReady;
}

$("opensetup").addEventListener("click", () => {
  chrome.tabs.create({ url: chrome.runtime.getURL("setup.html") });
});

(async () => {
  const helper = await pingHelper();
  helperReady = helperOk(helper);
  $("nohelper").hidden = helperReady;
  if (helper && !helperReady) $("nohelper-msg").textContent = "The download helper needs an update.";
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab && isYouTubeVideo(tab.url)) {
    videoUrl = tab.url;
    $("title").textContent = tab.title;
  } else {
    $("title").textContent = "Open a YouTube video tab first.";
  }
  const { status } = await chrome.storage.session.get("status");
  render(status);
})();

chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "session" && changes.status) render(changes.status.newValue);
});

$("download").addEventListener("click", async () => {
  const res = await chrome.runtime.sendMessage({
    type: "download", url: videoUrl, quality: $("quality").value,
  });
  if (!res.ok) $("status").textContent = res.error;
});
