// Service worker: runs on install and can handle long-lived events.
chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.set({ lastTerm: "" });
  console.log("Page Helper installed");
});
