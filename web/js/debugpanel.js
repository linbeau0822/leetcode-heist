// Time-travel debugger panel: record one run on the server, then scrub through it freely.
import { api } from './api.js';
import { icon } from './pixel.js';
import { sfx } from './sound.js';

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const SUPPORTED = ['python', 'javascript'];

export class DebugPanel {
  constructor(app, mission) {
    this.app = app; this.m = mission;
    this.trace = null; this.i = 0; this.frameSel = 0; this.stale = false; this.busy = false;
    $('#m-debug-ico').innerHTML = icon('bug', 2);
    $('#m-debug').onclick = () => this.start();
    $('#dbg-run').onclick = () => this.start();
    $('#dbg-into').onclick = () => this.go(this.i + 1);
    $('#dbg-back').onclick = () => this.go(this.i - 1);
    $('#dbg-over').onclick = () => this.go(this.findOver());
    $('#dbg-out').onclick = () => this.go(this.findOut());
    $('#dbg-cont').onclick = () => this.go(this.findBreak(1));
    $('#dbg-rcont').onclick = () => this.go(this.findBreak(-1));
    $('#dbg-slider').oninput = (e) => this.go(+e.target.value);
    $('#dbg-stack').addEventListener('click', (e) => {
      const r = e.target.closest('[data-k]'); if (!r) return;
      this.frameSel = +r.dataset.k; this.render();
    });
    this.m.editor.onBreakpoints((set) => {
      if (this.m.p) localStorage.setItem(this.bpKey(), JSON.stringify([...set]));
      if (this.trace) this.render();
    });
    document.addEventListener('keydown', (e) => {
      if ($('#mission').classList.contains('hidden') || !this.trace) return;
      const k = e.key, sh = e.shiftKey;
      const act = k === 'F7' ? (sh ? () => this.go(this.i - 1) : () => this.go(this.i + 1))
        : k === 'F8' ? (sh ? () => this.go(this.findOut()) : () => this.go(this.findOver()))
          : k === 'F9' ? (sh ? () => this.go(this.findBreak(-1)) : () => this.go(this.findBreak(1))) : null;
      if (act) { e.preventDefault(); this.showTab(); act(); }
    });
  }
  bpKey() { return `hc-bp-${this.app.pid}-${this.m.p.id}-${this.m.lang}`; }
  get supported() { return SUPPORTED.includes(this.m.lang) && this.app.meta.languages.find(l => l.id === this.m.lang)?.available; }

  // Called when a problem opens or the language changes.
  load() {
    this.trace = null; this.i = 0; this.frameSel = 0; this.stale = false;
    let bps = [];
    try { bps = JSON.parse(localStorage.getItem(this.bpKey()) || '[]'); } catch (_) { /* ignore */ }
    this.m.editor.setBreakpoints(bps);
    this.m.editor.setExecLine(null);
    const sel = $('#dbg-case');
    sel.innerHTML = this.m.p.examples.map((_, k) => `<option value="${k}">Example ${k + 1}</option>`).join('') + '<option value="custom">Custom input</option>';
    const b = $('#m-debug');
    b.disabled = !this.supported;
    b.title = this.supported ? 'Step through your code on one test case' : 'The debugger supports Python and JavaScript';
    this.render();
  }
  markStale() {
    if (this.trace && !this.stale) { this.stale = true; this.renderMsg(); }
  }
  showTab() { this.m.showTab('#r-tabs', null, 'debug'); }

  async start() {
    if (this.busy) return;
    this.showTab();
    if (!this.supported) { this.render(); return; }
    const c = $('#dbg-case').value;
    const body = { problem: this.m.p.id, lang: this.m.lang, code: this.m.editor.value };
    if (c === 'custom') {
      try { body.args = [...document.querySelectorAll('#r-custom textarea')].map(t => JSON.parse(t.value)); }
      catch (e) { this.trace = null; this.msg(`Custom input must be valid JSON (edit it in the Custom input tab): ${e.message}`, 'bad'); return; }
    } else body.case = +c;
    this.busy = true;
    this.m.flushSave();
    $('#dbg-run').disabled = $('#m-debug').disabled = true;
    this.msg('Recording your run…');
    try {
      this.trace = await api.post(`/api/player/${this.app.pid}/debug`, body);
      this.stale = false; this.frameSel = 0;
      const steps = this.trace.steps;
      this.i = 0;
      if (steps.length) {
        const first = this.findBreak(1, -1);
        this.i = this.isBreak(first) ? first : 0;
      }
      sfx.play('click');
    } catch (e) {
      this.trace = null;
      this.msg(e.message, 'bad');
    }
    this.busy = false;
    $('#dbg-run').disabled = false;
    $('#m-debug').disabled = !this.supported;
    this.render();
  }

  // ---------------------------------------------------------------- navigation
  get steps() { return this.trace?.steps || []; }
  depth(i) { return this.steps[i]?.s.length ?? 0; }
  isBreak(i) { const s = this.steps[i]; return !!s && s.e !== 'return' && this.m.editor.bps.has(s.l); }
  findBreak(dir, from = this.i) {
    for (let j = from + dir; j >= 0 && j < this.steps.length; j += dir) if (this.isBreak(j) && this.steps[j].l !== this.steps[from]?.l) return j;
    for (let j = from + dir; j >= 0 && j < this.steps.length; j += dir) if (this.isBreak(j)) return j;
    return dir > 0 ? this.steps.length - 1 : 0;
  }
  findOver() {
    const d = this.depth(this.i);
    for (let j = this.i + 1; j < this.steps.length; j++) if (this.depth(j) <= d || this.isBreak(j)) return j;
    return this.steps.length - 1;
  }
  findOut() {
    const d = this.depth(this.i);
    for (let j = this.i + 1; j < this.steps.length; j++) if (this.depth(j) < d || this.isBreak(j)) return j;
    return this.steps.length - 1;
  }
  go(j) {
    if (!this.steps.length) return;
    this.i = Math.max(0, Math.min(this.steps.length - 1, j));
    this.frameSel = 0;
    this.render();
  }

  // ---------------------------------------------------------------- rendering
  msg(text, kind = '') { const m = $('#dbg-msg'); m.className = 'dbg-msg ' + kind; m.innerHTML = text; }
  renderMsg() {
    const t = this.trace;
    if (!t) return;
    if (t.compile_error) return this.msg(`<b>Your code doesn't compile.</b>\n${esc(t.compile_error)}`, 'bad');
    const n = t.steps.length, fmt = (v) => esc(JSON.stringify(v));
    let h = '';
    if (this.stale) h += '<b>Code changed since this run</b> - press Debug to record again. ';
    if (t.truncated) h += `<b>Stopped after ${t.max_steps} steps</b> (an infinite loop, or a very long run). You can step through the first ${t.max_steps}. `;
    const atEnd = this.i === n - 1;
    if (atEnd || !n) {
      if (t.error) h += `<span class="bad">Crashed:</span>\n${esc(t.error)}`;
      else if ('got' in t) {
        h += `Returned <b>${fmt(t.got)}</b>`;
        if ('expected' in t) h += JSON.stringify(t.got) === JSON.stringify(t.expected) ? ' <span class="good">✓ matches expected</span>' : ` <span class="bad">expected ${fmt(t.expected)}</span> <span class="muted">(order may not matter for this problem)</span>`;
      }
    } else if (!this.stale && !t.truncated) {
      h += `<span class="muted">Recorded ${n} steps on ${t.args ? esc(this.m.argsText(t.args)) : 'this input'}. Click line numbers to set breakpoints.</span>`;
    }
    this.msg(h, this.stale || t.truncated || t.error ? 'warn' : '');
  }
  render() {
    const vars = $('#dbg-vars'), stack = $('#dbg-stack'), out = $('#dbg-stdout'), slider = $('#dbg-slider'), pos = $('#dbg-pos');
    const ctl = document.querySelectorAll('.dbg-ctl button');
    if (!this.supported) {
      this.m.editor.setExecLine(null);
      vars.innerHTML = stack.innerHTML = ''; out.textContent = ''; pos.textContent = ''; slider.disabled = true;
      ctl.forEach(b => { b.disabled = true; });
      $('#dbg-run').disabled = true;
      this.msg(`The step debugger works in <b>Python</b> and <b>JavaScript</b>. In ${esc(this.app.langName(this.m.lang))}, use print statements: their output shows under each lock.`, 'warn');
      return;
    }
    $('#dbg-run').disabled = this.busy;
    const steps = this.steps, n = steps.length;
    ctl.forEach(b => { b.disabled = !n; });
    slider.disabled = !n; slider.max = Math.max(0, n - 1); slider.value = this.i;
    if (!this.trace) {
      this.m.editor.setExecLine(null);
      vars.innerHTML = '<div class="muted">Pick a test case and press <b>Debug</b>. Click line numbers in the editor to add breakpoints.</div>';
      stack.innerHTML = ''; out.textContent = ''; pos.textContent = '';
      if (!this.busy) this.msg('');
      return;
    }
    this.renderMsg();
    if (!n) { this.m.editor.setExecLine(null); vars.innerHTML = stack.innerHTML = ''; out.textContent = this.trace.stdout || ''; pos.textContent = ''; return; }
    const s = steps[this.i];
    const kind = s.x ? 'exception' : s.e === 'return' ? 'return' : s.e === 'call' ? 'call' : 'line';
    this.m.editor.setExecLine(this.stale ? null : s.l, kind);
    pos.innerHTML = `Step <b>${this.i + 1}</b>/${n} · line ${s.l}${kind === 'call' ? ' · entering' : kind === 'return' ? ' · returning' : ''}${this.isBreak(this.i) ? ' · <span class="bpdot">●</span> breakpoint' : ''}`;
    // call stack (top first); clicking a caller shows its variables as of when it last ran
    stack.innerHTML = s.s.map(([uid, fn, line], k) => `<div class="dbg-frame ${k === this.frameSel ? 'sel' : ''}" data-k="${k}">${k === 0 ? '▶' : ' '} ${esc(fn)}() <span class="muted">line ${line}</span></div>`).join('');
    const [uid, fnName] = s.s[this.frameSel] || s.s[0];
    let cur = s, at = this.i;
    if (this.frameSel > 0) { for (let j = this.i; j >= 0; j--) if (steps[j].s[0][0] === uid) { cur = steps[j]; at = j; break; } }
    let prev = null;
    for (let j = at - 1; j >= 0; j--) if (steps[j].s[0][0] === uid) { prev = steps[j]; break; }
    $('#dbg-frame').textContent = `in ${fnName}()` + (this.frameSel > 0 ? ' (as of its last line)' : '');
    let h = '';
    if (this.frameSel === 0 && s.r !== undefined) h += `<div class="dbg-var ret"><span class="k">↶ returns</span><span class="v">${esc(s.r)}</span></div>`;
    if (this.frameSel === 0 && s.x) h += `<div class="dbg-var exc"><span class="k">raises</span><span class="v">${esc(s.x)}</span></div>`;
    const entries = Object.entries(cur.v);
    if (!entries.length && !h) h = '<div class="muted">No local variables yet.</div>';
    for (const [k, v] of entries) {
      const changed = prev && prev.v[k] !== v;
      h += `<div class="dbg-var ${changed ? 'chg' : ''}" title="${changed && k in prev.v ? 'was ' + esc(prev.v[k]) : ''}"><span class="k">${esc(k)}</span><span class="v">${esc(v)}</span></div>`;
    }
    vars.innerHTML = h;
    const full = this.trace.stdout || '';
    out.textContent = (this.i === n - 1 ? full : full.slice(0, s.o)) || '';
    out.scrollTop = out.scrollHeight;
  }
}
