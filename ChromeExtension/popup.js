const $ = (id) => document.getElementById(id);

async function activeTabId() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab.id;
}

// Functions below are injected into the page, so they must be self-contained.
function countWords() {
  const text = document.body.innerText.trim();
  return text ? text.split(/\s+/).length : 0;
}

function highlight(term) {
  document.querySelectorAll("mark[data-page-helper]").forEach((m) => {
    m.replaceWith(document.createTextNode(m.textContent));
  });
  document.body.normalize();
  if (!term) return 0;
  const re = new RegExp(term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) {
    const n = walker.currentNode;
    if (!["SCRIPT", "STYLE", "NOSCRIPT"].includes(n.parentElement.tagName) && re.test(n.nodeValue)) nodes.push(n);
    re.lastIndex = 0;
  }
  let hits = 0;
  for (const n of nodes) {
    const frag = document.createDocumentFragment();
    let last = 0;
    n.nodeValue.replace(re, (m, i) => {
      frag.append(n.nodeValue.slice(last, i));
      const mark = document.createElement("mark");
      mark.dataset.pageHelper = "1";
      mark.textContent = m;
      frag.append(mark);
      last = i + m.length;
      hits++;
    });
    frag.append(n.nodeValue.slice(last));
    n.replaceWith(frag);
  }
  return hits;
}

async function run(func, args = []) {
  const [{ result }] = await chrome.scripting.executeScript({
    target: { tabId: await activeTabId() },
    func,
    args,
  });
  return result;
}

$("count").addEventListener("click", async () => {
  try {
    $("result").textContent = `${await run(countWords)} words`;
  } catch (e) {
    $("result").textContent = "Can't run on this page.";
  }
});

$("highlight").addEventListener("click", async () => {
  const term = $("term").value.trim();
  chrome.storage.local.set({ lastTerm: term });
  try {
    $("result").textContent = `${await run(highlight, [term])} matches`;
  } catch (e) {
    $("result").textContent = "Can't run on this page.";
  }
});

$("clear").addEventListener("click", async () => {
  try {
    await run(highlight, [""]);
    $("result").textContent = "Cleared";
  } catch (e) {
    $("result").textContent = "Can't run on this page.";
  }
});

chrome.storage.local.get("lastTerm", ({ lastTerm }) => {
  if (lastTerm) $("term").value = lastTerm;
});
