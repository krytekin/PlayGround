const $ = (id) => document.getElementById(id);
let os = "linux";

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

$("download").addEventListener("click", async () => {
  const text = await buildInstaller();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "application/octet-stream" }));
  a.download = os === "win" ? "install-ytdlp-helper.bat" : "install-ytdlp-helper.sh";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
});

async function refresh() {
  const res = await pingHelper();
  const state = $("state");
  if (helperOk(res)) {
    state.textContent = "Helper installed ✓";
    state.className = "badge ok";
    $("install").hidden = true;
    $("ready").hidden = false;
    $("tools").textContent =
      `yt-dlp: ${res.ytdlp ? "found" : "MISSING"} · ffmpeg: ${res.ffmpeg ? "found" : "missing (merging video+audio and mp3 won't work)"}`;
  } else {
    state.textContent = res ? "Helper needs an update - download and run the installer again" : "Helper not installed";
    state.className = "badge bad";
    $("install").hidden = false;
    $("ready").hidden = true;
  }
}

(async () => {
  os = (await chrome.runtime.getPlatformInfo()).os;
  $("run-win").hidden = os !== "win";
  $("run-unix").hidden = os === "win";
  $("extid").textContent = chrome.runtime.id;
  await refresh();
  setInterval(refresh, 2000);
})();
