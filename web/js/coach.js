// "The Fixer": AI coach tab in the mission screen. Streams feedback on the player's code.
import { highlight } from './editor.js';
import { icon } from './pixel.js';
import { sfx } from './sound.js';

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const LANG_ALIAS = { py: 'python', python: 'python', python3: 'python', js: 'javascript', javascript: 'javascript', ts: 'javascript', typescript: 'javascript',
  java: 'java', kotlin: 'kotlin', kt: 'kotlin', cpp: 'cpp', 'c++': 'cpp', c: 'cpp', cc: 'cpp', go: 'go', golang: 'go', rust: 'rust', rs: 'rust' };
const REVIEW_PROMPT = 'Review my current code.';

function inline(s) {
  const parts = esc(s).split(/(`[^`]+`)/);
  return parts.map((p, i) => i % 2 ? `<code>${p.slice(1, -1)}</code>`
    : p.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s.,;:!?)]|$)/g, '$1<em>$2</em>')).join('');
}
export function markdown(src, defaultLang) {
  const lines = src.split('\n');
  let html = '', list = null, i = 0;
  const close = () => { if (list) { html += `</${list}>`; list = null; } };
  const special = /^(```|\s*[-*] |\s*\d+[.)] |#{1,6} )/;
  while (i < lines.length) {
    const l = lines[i];
    if (/^\s*```/.test(l)) {
      close();
      const lang = LANG_ALIAS[l.trim().slice(3).trim().toLowerCase()] || defaultLang;
      const buf = []; i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) buf.push(lines[i++]);
      i++;
      html += `<div class="cblock"><button class="copy" type="button">COPY</button><pre>${highlight(buf.join('\n'), lang)}</pre></div>`;
      continue;
    }
    let m;
    if ((m = l.match(/^\s*[-*] (.*)/))) { if (list !== 'ul') { close(); html += '<ul>'; list = 'ul'; } html += `<li>${inline(m[1])}</li>`; i++; continue; }
    if ((m = l.match(/^\s*\d+[.)] (.*)/))) { if (list !== 'ol') { close(); html += '<ol>'; list = 'ol'; } html += `<li>${inline(m[1])}</li>`; i++; continue; }
    close();
    if ((m = l.match(/^#{1,6} (.*)/))) { html += `<h5>${inline(m[1])}</h5>`; i++; continue; }
    if (!l.trim()) { i++; continue; }
    const buf = [l]; i++;
    while (i < lines.length && lines[i].trim() && !special.test(lines[i])) buf.push(lines[i++]);
    html += `<p>${buf.map(inline).join('<br>')}</p>`;
  }
  close();
  return html;
}
function hash(s) { let h = 5381; for (let i = 0; i < s.length; i++) h = (h * 33 ^ s.charCodeAt(i)) >>> 0; return h.toString(36); }

export class Coach {
  constructor(app, mission) {
    this.app = app; this.m = mission;
    this.log = $('#coach-log'); this.input = $('#coach-input');
    this.busy = false; this.msgs = []; this.reviewed = null;
    $('#coach-avatar').innerHTML = icon('fixer', 4);
    $('#coach-tab-ico').innerHTML = icon('fixer', 2);
    const ai = app.meta.ai || {};
    $('#coach-model').textContent = ai.enabled ? `${ai.provider === 'anthropic' ? 'Claude' : ai.provider} · ${ai.model}` : 'offline';
    $('#coach-form').onsubmit = (e) => { e.preventDefault(); const t = this.input.value.trim(); if (t) { this.input.value = ''; this.send(t); } };
    this.input.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.metaKey) { e.preventDefault(); $('#coach-form').requestSubmit(); }
      if (e.key === 'Escape') this.input.blur();
    });
    $('#coach-review').onclick = () => this.send(REVIEW_PROMPT, true);
    $('#coach-clear').onclick = () => { if (this.busy) return; this.msgs = []; this.reviewed = null; this.save(); this.render(); };
    this.log.addEventListener('click', (e) => {
      const b = e.target.closest('.copy'); if (!b) return;
      navigator.clipboard?.writeText(b.parentElement.querySelector('pre').innerText).then(() => { b.textContent = 'COPIED'; setTimeout(() => { b.textContent = 'COPY'; }, 1200); });
    });
  }
  get enabled() { return !!this.app.meta.ai?.enabled; }
  get active() { return !$('#mission').classList.contains('hidden') && document.querySelector('#m-tabs button.active')?.dataset.tab === 'coach'; }
  key() { return `hc-coach-${this.app.pid}-${this.m.p.id}`; }
  load() {
    try { const d = JSON.parse(localStorage.getItem(this.key()) || '{}'); this.msgs = d.msgs || []; this.reviewed = d.reviewed || null; }
    catch (_) { this.msgs = []; this.reviewed = null; }
    this.msgs = this.msgs.filter(m => !m.pending);
    this.render();
  }
  save() {
    try { localStorage.setItem(this.key(), JSON.stringify({ msgs: this.msgs.slice(-40), reviewed: this.reviewed })); } catch (_) { /* storage full */ }
  }
  sig() {
    const s = this.m.resultSummary();
    return { code: hash(this.m.lang + '\u0000' + this.m.editor.value), result: s ? `${s.mode}:${s.status}:${s.passed}/${s.total}` : '' };
  }
  needsReview() {
    const now = this.sig(), r = this.reviewed;
    return !r || typeof r !== 'object' || r.code !== now.code || (now.result && now.result !== r.result);
  }
  activate() {
    if (!this.enabled) return this.render();
    if (!this.busy && this.needsReview()) this.send(REVIEW_PROMPT, true);
    setTimeout(() => this.input.focus(), 30);
  }
  onResult(mode) {
    if (mode !== 'custom' && this.active && this.enabled && !this.busy) this.send(REVIEW_PROMPT, true);
  }

  async send(text, auto = false) {
    if (this.busy || !this.enabled || !this.m.p) return;
    this.busy = true;
    $('#coach-review').disabled = true;
    const reply = { role: 'assistant', content: '', pending: true };
    this.msgs.push({ role: 'user', content: text, auto }, reply);
    this.render();
    const sig = this.sig();
    const history = this.msgs.filter(m => !m.pending && !m.error).map(m => ({ role: m.role, content: m.content }));
    try {
      const res = await fetch(`/api/player/${this.app.pid}/coach`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ problem: this.m.p.id, lang: this.m.lang, code: this.m.editor.value, results: this.m.resultSummary(), messages: history }),
      });
      if (!res.ok) {
        let j = {}; try { j = await res.json(); } catch (_) { /* */ }
        throw new Error(j.error || `Server error ${res.status}`);
      }
      const reader = res.body.getReader(), dec = new TextDecoder();
      let last = 0;
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        reply.content += dec.decode(value, { stream: true });
        if (performance.now() - last > 50) { this.renderLast(); last = performance.now(); }
      }
      reply.content += dec.decode();
      const k = reply.content.indexOf('\x1eERR ');
      if (k >= 0) { reply.error = reply.content.slice(k + 5).trim(); reply.content = reply.content.slice(0, k).trim(); }
      if (!reply.content && !reply.error) reply.error = 'The Fixer had nothing to say. Try again.';
      if (!reply.error) { this.reviewed = sig; sfx.play('click'); }
    } catch (e) {
      reply.error = e.message;
    }
    reply.pending = false;
    this.busy = false;
    $('#coach-review').disabled = false;
    this.save();
    this.render();
  }

  msgHtml(m) {
    if (m.role === 'user') {
      return m.auto ? `<div class="msg auto">▶ You asked the Fixer to look over your code.</div>`
        : `<div class="msg you"><div class="who">YOU</div>${esc(m.content).replace(/\n/g, '<br>')}</div>`;
    }
    const body = m.content ? markdown(m.content, this.m.lang) : '';
    const err = m.error ? `<div class="cerr">${icon('jam', 2)} ${esc(m.error)}</div>` : '';
    const cursor = m.pending ? `<span class="cursor">${m.content ? '' : 'Casing your code'}█</span>` : '';
    return `<div class="msg ai ${m.error && !m.content ? 'err' : ''}"><div class="who">${icon('fixer', 2)} THE FIXER</div>${body}${err}${cursor}</div>`;
  }
  render() {
    if (!this.enabled) {
      this.log.innerHTML = `<div class="msg ai setup"><div class="who">${icon('fixer', 2)} THE FIXER</div>
        <p>I'm not connected to a brain yet. To switch me on:</p>
        <ol><li>Create a file named <code>.env</code> next to <code>docker-compose.yml</code> containing<br><code>ANTHROPIC_API_KEY=sk-ant-...</code></li>
        <li>Run <code>docker compose up -d</code> again.</li></ol>
        <p>Prefer a free local model? Set <code>HEIST_AI_BASE_URL</code> and <code>HEIST_AI_MODEL</code> instead (see <code>.env.example</code>).</p></div>`;
      $('#coach-review').disabled = true;
      this.input.disabled = true;
      return;
    }
    this.input.disabled = false;
    $('#coach-review').disabled = this.busy;
    this.log.innerHTML = this.msgs.length ? this.msgs.map(m => this.msgHtml(m)).join('')
      : `<div class="msg auto">Open this tab or hit <b>Review my code</b> and the Fixer will look over your solution.</div>`;
    this.log.scrollTop = this.log.scrollHeight;
  }
  renderLast() {
    const nodes = this.log.querySelectorAll('.msg');
    const lastNode = nodes[nodes.length - 1];
    const stick = this.log.scrollHeight - this.log.scrollTop - this.log.clientHeight < 60;
    if (lastNode) lastNode.outerHTML = this.msgHtml(this.msgs[this.msgs.length - 1]);
    if (stick) this.log.scrollTop = this.log.scrollHeight;
  }
}
