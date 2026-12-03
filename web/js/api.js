export function today() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
async function handle(r) {
  let j = {};
  try { j = await r.json(); } catch (_) { /* empty */ }
  if (!r.ok) throw new Error(j.error || `Server error ${r.status}`);
  return j;
}
export const api = {
  get: (path) => fetch(path, { cache: 'no-store' }).then(handle),
  post: (path, body) => fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }).then(handle),
  beacon: (path, body) => navigator.sendBeacon && navigator.sendBeacon(path, JSON.stringify(body)),
};
