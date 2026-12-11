const $ = id => document.getElementById(id);
const WORKSPACE_URL = "https://briefthread.onrender.com/";

function setStatus(message) {
  $("status").textContent = message;
}

$("capture").addEventListener("click", async () => {
  $("capture").disabled = true;
  setStatus("Reading the text selected on the active page…");
  try {
    const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
    if (!tab?.id) throw new Error("No active tab is available.");
    const results = await chrome.scripting.executeScript({
      target: {tabId: tab.id},
      func: () => window.getSelection()?.toString() || "",
    });
    const selected = String(results?.[0]?.result || "").trim();
    if (!selected) throw new Error("Select some text on the page first, then capture it.");
    $("message").value = selected;
    $("copy").disabled = false;
    setStatus("Captured locally. Review the text before copying it to BriefThread.");
  } catch (error) {
    setStatus(error?.message || "Could not capture the selected text on this page.");
  } finally {
    $("capture").disabled = false;
  }
});

$("message").addEventListener("input", () => {
  $("copy").disabled = !$("message").value.trim();
});

$("copy").addEventListener("click", async () => {
  const text = $("message").value.trim();
  if (!text) {
    setStatus("There is no text to copy.");
    return;
  }
  try {
    await navigator.clipboard.writeText(text);
    setStatus("Copied. Open BriefThread and paste it manually into the message field.");
  } catch {
    setStatus("Clipboard access was blocked. Select the text above and copy it manually.");
  }
});

$("open").addEventListener("click", () => {
  chrome.tabs.create({url: WORKSPACE_URL});
});
