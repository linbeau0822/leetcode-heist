// The heist screen: briefing + editor + test "locks".
import { api, today } from './api.js';
import { CodeEditor } from './editor.js';
import { sfx } from './sound.js';
import { icon } from './pixel.js';
import { Coach } from './coach.js';
import { DebugPanel } from './debugpanel.js';

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const fmt = (v) => JSON.stringify(v);

function md(text) {
  return text.split(/\n\s*\n/).map(p => '<p>' + esc(p)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/\n/g, '<br>') + '</p>').join('');
}
const COMPARE_NOTE = {
  unordered: 'Any order of the returned items is accepted.',
  unordered_deep: 'Any order is accepted, both for the groups and inside each group.',
  unordered_inner: 'Items inside each inner list may be in any order.',
};
const STATUS_TEXT = {
  accepted: 'Vault cracked!', wrong_answer: 'A lock jammed: wrong answer', runtime_error: 'Alarm tripped: runtime error',
  time_limit: 'Too slow: time limit exceeded', compile_error: 'Your tools broke: compile error', ran: 'Custom run finished',
};

export class Mission {
  constructor(app) {
    this.app = app;
    this.editor = new CodeEditor($('#m-editor'), { breakpoints: true });
    this.cache = {};
    this.busy = false;
    this.saveTimer = null;
    this.editor.onChange(() => { this.scheduleSave(); this.debug?.markStale(); });
    this.coach = new Coach(app, this);
    this.debug = new DebugPanel(app, this);
    $('#m-close').onclick = () => this.app.closeOverlay('mission');
    $('#m-run').onclick = () => this.run('run');
    $('#m-submit').onclick = () => this.run('submit');
    $('#m-lang').onchange = (e) => this.switchLang(e.target.value);
    $('#m-reset').onclick = () => this.reset();
    this.tabs('#m-tabs', '.m-left');
    this.tabs('#r-tabs', '.results');
    document.addEventListener('keydown', (e) => {
      if ($('#mission').classList.contains('hidden') || !$('#splash').classList.contains('hidden')) return;
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); this.run('submit'); }
      else if ((e.ctrlKey || e.metaKey) && e.key === "'") { e.preventDefault(); this.run('run'); }
    });
  }
  tabs(navSel) {
    $(navSel).addEventListener('click', (e) => {
      const b = e.target.closest('button[data-tab]');
      if (!b) return;
      this.showTab(navSel, null, b.dataset.tab);
      if (b.dataset.tab === 'coach') this.coach.activate();
    });
  }
  showTab(navSel, _scope, tab) {
    const nav = $(navSel);
    nav.querySelectorAll('button').forEach(x => x.classList.toggle('active', x.dataset.tab === tab));
    nav.parentElement.querySelectorAll(':scope > .tab-pane').forEach(p => p.classList.toggle('active', p.dataset.pane === tab));
  }

  async open(pid) {
    this.app.openOverlay('mission');
    let p = this.cache[pid];
    if (!p) {
      try { p = this.cache[pid] = await api.get('/api/problem/' + encodeURIComponent(pid)); }
      catch (e) { this.app.toast(e.message, 'bad'); this.app.closeOverlay('mission'); return; }
    }
    this.p = p;
    this.lastRun = null;
    const st = this.app.state;
    const solved = st.solved[pid];
    const district = this.app.world.jobs[pid]?.district?.name || p.topic;
    $('#m-kicker').textContent = `THE JOB · ${district.toUpperCase()}`;
    $('#m-name').textContent = p.title;
    const d = $('#m-diff'); d.textContent = p.difficulty; d.className = 'diff ' + p.difficulty;
    $('#m-topic').textContent = p.topic;
    const ms = $('#m-status');
    const langsSolved = solved ? Object.keys(solved.langs).map(l => this.app.langName(l)).join(', ') : '';
    ms.className = 'tag ' + (solved ? (solved.rematch ? 'warn' : 'ok') : '');
    ms.textContent = solved ? (solved.rematch ? `Rematch ready ↻ (${langsSolved})` : `Cracked ✓ ${langsSolved}`) : `Uncracked · ${st.attempts[pid] || 0} attempts`;
    const pay = { Easy: [500, 100], Medium: [1200, 250], Hard: [3000, 600] }[p.difficulty] || [1200, 250];
    const daily = st.daily === pid ? ' · DAILY x2' : '';
    $('#m-reward').textContent = !solved ? `Pays $${pay[0]} + ${pay[1]} XP${daily}` : solved.rematch ? `Rematch pays $${pay[0] / 2}${daily}` : 'New language pays 25%';
    this.renderBrief();
    this.renderHints();
    this.renderStash();
    this.renderCustom();
    const sel = $('#m-lang');
    const ok = (l) => l.available && this.p.starters[l.id] !== undefined;
    sel.innerHTML = this.app.meta.languages.map(l => `<option value="${l.id}" ${ok(l) ? '' : 'disabled'}>${esc(l.name)}${
      !l.available ? ' (not installed)' : ok(l) ? '' : ' (n/a for this one)'}</option>`).join('');
    const pref = this.app.prefs().lang;
    const avail = this.app.meta.languages.filter(ok).map(l => l.id);
    this.lang = avail.includes(pref) ? pref : avail[0];
    sel.value = this.lang;
    this.loadCode();
    this.resetResults();
    this.coach.load();
    this.debug.load();
    this.showTab('#m-tabs', '.m-left', 'brief');
    this.showTab('#r-tabs', '.results', 'locks');
    setTimeout(() => this.editor.focus(), 50);
  }

  codeFor(lang) {
    const pid = this.p.id, st = this.app.state;
    return st.drafts[pid]?.[lang] ?? st.solved[pid]?.langs[lang]?.code ?? this.p.starters[lang] ?? '';
  }
  loadCode() { this.editor.setValue(this.codeFor(this.lang), this.lang); $('#m-save').textContent = ''; }
  switchLang(lang) {
    this.flushSave();
    this.lang = lang;
    this.lastRun = null;
    this.app.setPref('lang', lang);
    this.loadCode();
    this.renderCustom();
    this.debug.load();
  }
  reset() {
    const b = $('#m-reset');
    if (!b.dataset.armed) {
      b.dataset.armed = '1'; b.textContent = 'Sure? Click again';
      setTimeout(() => { delete b.dataset.armed; b.textContent = 'Reset'; }, 2500);
      return;
    }
    delete b.dataset.armed; b.textContent = 'Reset';
    this.editor.setValue(this.p.starters[this.lang], this.lang);
    this.scheduleSave();
  }
  scheduleSave() {
    $('#m-save').textContent = 'editing…';
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.flushSave(), 900);
  }
  flushSave() {
    if (!this.p || !this.saveTimer) return;
    clearTimeout(this.saveTimer); this.saveTimer = null;
    const code = this.editor.value, pid = this.p.id, lang = this.lang;
    const st = this.app.state;
    (st.drafts[pid] ||= {})[lang] = code;
    api.post(`/api/player/${this.app.pid}/draft`, { problem: pid, lang, code })
      .then(() => { $('#m-save').textContent = 'draft saved'; })
      .catch(() => { $('#m-save').textContent = 'save failed'; });
  }

  signature() {
    const f = this.p.function;
    if (f.signature) return f.signature.replace(/ -> /g, ' → ');
    const ret = f.returns === 'void' ? `void (modifies ${f.outputArg} in place)` : f.returns;
    return `${f.name}(${f.params.map(x => `${x.name}: ${x.type}`).join(', ')}) → ${ret}`;
  }
  argsText(args) { return this.p.function.params.map((x, i) => `${x.name} = ${fmt(args[i])}`).join(', '); }
  renderBrief() {
    const p = this.p;
    let h = md(p.description);
    h += `<div class="sig">${esc(this.signature())}</div>`;
    if (COMPARE_NOTE[p.compare]) h += `<p class="muted" style="margin-top:8px">${COMPARE_NOTE[p.compare]}</p>`;
    h += '<h4>Examples</h4>';
    p.examples.forEach((t, i) => {
      h += `<div class="example"><b>Example ${i + 1}</b>\n<b>Input:</b>  ${esc(this.argsText(t.args))}\n<b>Output:</b> ${esc(fmt(t.expected))}</div>`;
    });
    if (p.constraints.length) h += '<h4>Constraints</h4><ul>' + p.constraints.map(c => `<li>${esc(c)}</li>`).join('') + '</ul>';
    h += `<h4>The vault</h4><p class="muted">${p.examples.length} example locks + ${p.hidden_count} hidden locks. ` +
      `<kbd>Ctrl</kbd>+<kbd>'</kbd> test run · <kbd>Ctrl</kbd>+<kbd>Enter</kbd> crack the vault.</p>`;
    $('#m-brief').innerHTML = h;
  }
  renderHints() {
    const key = 'hc-hints-' + this.p.id;
    const shown = +(localStorage.getItem(key) || 0);
    const hints = this.p.hints;
    const box = $('#m-hints');
    if (!hints.length) { box.innerHTML = '<p class="muted">No tips for this one. You\'re on your own.</p>'; return; }
    box.innerHTML = hints.map((t, i) => i < shown ? `<div class="hint">${md(t)}</div>`
      : i === shown ? `<div class="hint locked" data-i="${i}">${icon('lock', 2)} Ask your informant for tip ${i + 1}</div>` : '').join('');
    const lk = box.querySelector('.hint.locked');
    if (lk) lk.onclick = () => { localStorage.setItem(key, shown + 1); this.renderHints(); };
  }
  renderStash() {
    const s = this.app.state.solved[this.p.id];
    const box = $('#m-stash');
    if (!s) { box.innerHTML = '<p class="muted">Nothing stashed yet. Crack this vault and your solution is saved here.</p>'; return; }
    box.innerHTML = Object.entries(s.langs).map(([l, v]) => `<div class="stash-item"><header><b>${esc(this.app.langName(l))}</b>` +
      `<span class="muted">${new Date(v.at * 1000).toLocaleString()} · ${v.ms != null ? v.ms.toFixed(1) + ' ms total' : ''}</span>` +
      `<button class="btn small" data-load="${l}">Load</button></header><pre>${esc(v.code)}</pre></div>`).join('');
    box.querySelectorAll('[data-load]').forEach(b => b.onclick = () => {
      const l = b.dataset.load;
      if (l !== this.lang) { this.lang = l; $('#m-lang').value = l; this.app.setPref('lang', l); this.debug.load(); }
      this.editor.setValue(s.langs[l].code, l);
      this.scheduleSave();
    });
  }
  renderCustom() {
    const p = this.p, ex = p.examples[0]?.args || [];
    const box = $('#r-custom');
    box.innerHTML = p.function.params.map((x, i) => `<label>${esc(x.name)}: ${esc(x.type)}${x.note ? ` <span class="muted">(${esc(x.note)})</span>` : ''}</label><textarea data-i="${i}" rows="1">${esc(fmt(ex[i] ?? null))}</textarea>`).join('') +
      '<div><button class="btn small" id="c-run">▶ Run custom input</button></div><div class="out" id="c-out"></div>';
    $('#c-run').onclick = () => {
      try {
        const args = [...box.querySelectorAll('textarea')].map(t => JSON.parse(t.value));
        this.run('custom', [args]);
      } catch (e) { $('#c-out').innerHTML = `<span style="color:var(--red)">Inputs must be valid JSON: ${esc(e.message)}</span>`; }
    };
  }

  resetResults() {
    $('#r-summary').className = 'r-summary';
    $('#r-summary').textContent = 'Run your code to start picking the locks.';
    $('#r-locks').innerHTML = '';
    $('#r-detail').innerHTML = '';
    $('#r-console').textContent = '';
  }

  async run(mode, custom) {
    if (this.busy || !this.p) return;
    this.flushSave();
    this.busy = true;
    $('#m-run').disabled = $('#m-submit').disabled = true;
    const n = mode === 'submit' ? this.p.examples.length + this.p.hidden_count : mode === 'custom' ? custom.length : this.p.examples.length;
    const sum = $('#r-summary');
    sum.className = 'r-summary';
    sum.textContent = mode === 'submit' ? 'Cracking the vault…' : 'Testing the locks…';
    $('#r-detail').innerHTML = '';
    if (mode !== 'custom') {
      this.showTab('#r-tabs', '.results', 'locks');
      $('#r-locks').innerHTML = Array.from({ length: n }, (_, i) => `<div class="lock spin"><span class="ic">${icon('lock', 3)}</span><small>${i + 1}</small></div>`).join('');
    } else $('#c-out').textContent = 'Running…';
    let res;
    try {
      res = await api.post(`/api/player/${this.app.pid}/run`, { problem: this.p.id, lang: this.lang, code: this.editor.value, mode, custom, day: today() });
    } catch (e) {
      res = { status: 'error', message: e.message };
    }
    this.busy = false;
    $('#m-run').disabled = $('#m-submit').disabled = false;
    this.lastRun = { mode, res, code: this.editor.value, lang: this.lang };
    if (mode === 'custom') return this.showCustom(res);
    this.show(res, mode);
    this.coach.onResult(mode);
  }

  resultSummary() {
    const lr = this.lastRun;
    if (!lr || lr.lang !== this.lang) return null;
    const r = lr.res;
    const out = { mode: lr.mode, status: r.status === 'error' ? 'error: ' + r.message : r.status, passed: r.passed ?? 0, total: r.total ?? 0,
      code_changed: this.editor.value !== lr.code };
    if (r.compile_output) out.compile_output = r.compile_output.slice(0, 4000);
    out.failing = (r.results || []).filter(x => !['pass', 'ran', 'notrun'].includes(x.status)).slice(0, 2)
      .map(x => ({ args: x.args, expected: x.expected, got: x.got, error: x.error, stdout: (x.stdout || '').slice(0, 800) }));
    if (lr.mode === 'custom' && r.results?.[0]) out.failing = [{ args: r.results[0].args, got: r.results[0].got, error: r.results[0].error }];
    return out;
  }

  showCustom(res) {
    const out = $('#c-out');
    if (res.status === 'error') { out.innerHTML = `<span style="color:var(--red)">${esc(res.message)}</span>`; return; }
    if (res.status === 'compile_error') { out.innerHTML = `<span style="color:var(--red)">${esc(res.compile_output)}</span>`; return; }
    const r = res.results[0];
    let h = '';
    if (r.status === 'ran') h += `<b>Output:</b> ${esc(fmt(r.got))}   <span class="muted">${r.ms != null ? r.ms.toFixed(2) + ' ms' : ''}</span>\n`;
    if (r.error) h += `<span style="color:var(--red)">${esc(r.error)}</span>\n`;
    if (r.stdout) h += `<b>Stdout:</b>\n${esc(r.stdout)}`;
    out.innerHTML = h;
  }

  show(res, mode) {
    const sum = $('#r-summary'), locks = $('#r-locks'), con = $('#r-console');
    if (res.status === 'error') {
      sum.className = 'r-summary bad'; sum.textContent = res.message || 'Something went wrong';
      locks.innerHTML = ''; sfx.play('fail'); return;
    }
    if (res.status === 'compile_error') {
      sum.className = 'r-summary bad'; sum.textContent = STATUS_TEXT.compile_error;
      locks.innerHTML = '';
      con.textContent = res.compile_output;
      this.showTab('#r-tabs', '.results', 'console');
      sfx.play('fail');
      return;
    }
    const results = res.results;
    con.textContent = (res.stderr ? res.stderr + '\n' : '') + results.map((r, i) => r.stdout ? `--- lock ${i + 1} stdout ---\n${r.stdout}` : '').filter(Boolean).join('\n');
    locks.innerHTML = results.map((r, i) => `<div class="lock" data-i="${i}"><span class="ic">${icon('lock', 3)}</span><small>${i + 1}${r.hidden ? 'h' : ''}</small></div>`).join('');
    const els = [...locks.children];
    els.forEach(el => el.onclick = () => this.detail(results, +el.dataset.i));
    const firstBad = results.findIndex(r => r.status !== 'pass');
    let i = 0;
    const step = () => {
      if (i >= results.length) return this.finish(res, mode, firstBad);
      const r = results[i], el = els[i];
      el.classList.add(r.status);
      el.querySelector('.ic').innerHTML = icon(r.status === 'pass' || r.status === 'ran' ? 'unlock' : r.status === 'notrun' ? 'lock' : 'jam', 3);
      if (r.status === 'pass' && (results.length < 12 || i % 2 === 0)) sfx.play('unlock');
      else if (r.status !== 'pass' && r.status !== 'notrun' && i === firstBad) sfx.play('fail');
      i++;
      setTimeout(step, Math.max(35, 380 / results.length));
    };
    step();
  }

  finish(res, mode, firstBad) {
    const sum = $('#r-summary');
    const total = res.total, passed = res.passed;
    const timing = `<small>${res.time != null ? `ran in ${res.time.toFixed(2)}s` : ''}${res.compile_time ? ` · compiled in ${res.compile_time.toFixed(1)}s` : ''}</small>`;
    if (res.status === 'accepted') {
      sum.className = 'r-summary ok';
      sum.innerHTML = (mode === 'submit' ? `${STATUS_TEXT.accepted} ${passed}/${total} locks open` : `All ${total} example locks open. Now crack the vault to face the hidden locks.`) + timing;
    } else {
      sum.className = 'r-summary ' + (res.status === 'wrong_answer' ? 'warn' : 'bad');
      sum.innerHTML = `${STATUS_TEXT[res.status] || res.status} · ${passed}/${total} locks open` + timing;
    }
    this.detail(res.results, firstBad >= 0 ? firstBad : 0);
    if (mode === 'submit' && res.reward) this.app.afterSubmit(res, this.p);
  }

  detail(results, i) {
    const r = results[i]; if (!r) return;
    document.querySelectorAll('#r-locks .lock').forEach((el, k) => el.classList.toggle('sel', k === i));
    const row = (k, v, cls = '') => `<div class="row"><div class="k">${k}</div><div class="v ${cls}">${esc(v)}</div></div>`;
    let h = '';
    if (r.hidden && r.status === 'pass') {
      h = row('Lock ' + (i + 1), `Hidden lock opened${r.ms != null ? ` in ${r.ms.toFixed(2)} ms` : ''}.`, 'good');
    } else {
      if (r.args) h += row('Input', this.argsText(r.args));
      if ('expected' in r) h += row('Expected', fmt(r.expected), 'good');
      if ('got' in r) h += row('Your output', fmt(r.got), r.status === 'pass' ? 'good' : 'bad');
      if (r.error) h += row(r.status === 'timeout' ? 'Timeout' : 'Error', r.error, 'bad');
      if (r.status === 'notrun') h += row('Status', 'Not reached (an earlier lock crashed the run).');
      if (r.stdout) h += row('Stdout', r.stdout);
      if (r.ms != null) h += row('Time', r.ms.toFixed(3) + ' ms');
    }
    $('#r-detail').innerHTML = h;
  }
}
