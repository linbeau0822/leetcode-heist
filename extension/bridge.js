// Runs on the Heist City page (localhost). Tells the game the extension is installed and relays its requests
// to the background worker, which is the only part allowed to read leetcode.com cookies.
document.documentElement.setAttribute('data-heist-lc', '1');
window.addEventListener('message', (e) => {
  const m = e.data;
  if (e.source !== window || !m || m.source !== 'heist-city') return;
  chrome.runtime.sendMessage({ ...m, server: location.origin }, (reply) => {
    window.postMessage({ source: 'heist-lc-ext', id: m.id, ...(reply || { ok: false, error: chrome.runtime.lastError?.message || 'no reply' }) }, '*');
  });
});
