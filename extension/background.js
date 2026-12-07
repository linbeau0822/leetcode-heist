// Heist City: LeetCode Login
// Reads your leetcode.com session cookies and hands them to your local Heist City server, now and whenever
// LeetCode renews them. Cookies only ever go to leetcode.com and to the Heist City servers you connected.
const LC = 'https://leetcode.com';

async function lcCookies() {
  const [s, c] = await Promise.all([
    chrome.cookies.get({ url: LC, name: 'LEETCODE_SESSION' }),
    chrome.cookies.get({ url: LC, name: 'csrftoken' }),
  ]);
  return s && c && s.value ? { session: s.value, csrf: c.value } : null;
}

// Heist City players this browser keeps logged in: [{ server, pid }]
async function links() { return (await chrome.storage.local.get('links')).links || []; }
async function remember(server, pid) {
  const all = (await links()).filter(l => !(l.server === server && l.pid === pid));
  all.push({ server, pid });
  await chrome.storage.local.set({ links: all });
}
async function forget(server, pid) {
  await chrome.storage.local.set({ links: (await links()).filter(l => !(l.server === server && l.pid === pid)) });
}

async function push(server, pid, ck) {
  const r = await fetch(`${server}/api/player/${pid}/leetcode`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ op: 'link', session: ck.session, csrf: ck.csrf, via: 'extension' }),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(j.error || `HTTP ${r.status}`); e.status = r.status; throw e; }
  return j;
}

async function openLogin() {
  const tabs = await chrome.tabs.query({ url: LC + '/accounts/login/*' }).catch(() => []);
  if (tabs.length) return chrome.tabs.update(tabs[0].id, { active: true });
  return chrome.tabs.create({ url: LC + '/accounts/login/' });
}

// Called by the game. interactive = the player clicked "Log in with LeetCode": if there's no working session,
// open LeetCode's login page; the cookie listener below finishes the job once they've logged in.
async function connect(server, pid, interactive) {
  await remember(server, pid);
  const ck = await lcCookies();
  if (ck) {
    try { return { ok: true, lc: await push(server, pid, ck) }; }
    catch (e) { if (e.status !== 400) return { ok: false, error: e.message }; }   // 400 = LeetCode says logged out
  }
  if (!interactive) return { ok: false, needLogin: true };
  await openLogin();
  return { ok: false, waiting: true };
}

// Push the current session to every connected player (after a login, a renewal, and every few hours).
let timer = null;
async function syncAll() {
  const ck = await lcCookies();
  if (!ck) return;
  let loggedIn = false;
  for (const { server, pid } of await links()) {
    try { await push(server, pid, ck); loggedIn = true; } catch (_) { /* server down or not logged in yet */ }
  }
  if (loggedIn) {   // close the login tab we opened, if it's still sitting there
    const tabs = await chrome.tabs.query({ url: LC + '/accounts/login/*' }).catch(() => []);
    for (const t of tabs) chrome.tabs.remove(t.id).catch(() => {});
  }
}
chrome.cookies.onChanged.addListener(({ cookie, removed }) => {
  if (removed || !cookie.domain.endsWith('leetcode.com') || !['LEETCODE_SESSION', 'csrftoken'].includes(cookie.name)) return;
  clearTimeout(timer);
  timer = setTimeout(syncAll, 1000);
});
chrome.alarms.create('heist-refresh', { periodInMinutes: 360 });
chrome.alarms.onAlarm.addListener((a) => { if (a.name === 'heist-refresh') syncAll(); });
chrome.runtime.onStartup.addListener(syncAll);

chrome.runtime.onMessage.addListener((m, _sender, reply) => {
  if (m.type === 'connect') { connect(m.server, m.pid, !!m.interactive).then(reply, (e) => reply({ ok: false, error: String(e) })); return true; }
  if (m.type === 'forget') { forget(m.server, m.pid).then(() => reply({ ok: true })); return true; }
  if (m.type === 'ping') { reply({ ok: true, version: chrome.runtime.getManifest().version }); return false; }
  return false;
});
