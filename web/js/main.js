import { api, today } from './api.js';
import { buildWorld, BLOCK, DIFF_COLOR } from './world.js';
import { Game } from './game.js';
import { Mission } from './mission.js';
import { CodeEditor } from './editor.js';
import { sfx } from './sound.js';
import { icon, P } from './pixel.js';

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const money = (n) => n.toLocaleString('en-US');

const App = {
  meta: null, pid: null, state: null, world: null, game: null, mission: null, overlays: [],

  async start() {
    this.meta = await api.get('/api/meta');
    this.shopById = Object.fromEntries(this.meta.shop.map(s => [s.id, s]));
    await this.showLogin();
  },

  // ------------------------------------------------------------ login
  async showLogin() {
    const auto = +sessionStorage.getItem('hc-autologin');   // after a hot reload, jump straight back in
    sessionStorage.removeItem('hc-autologin');
    if (auto) { try { await this.enter(auto); this.checkLeetCode(true); return; } catch (_) { /* fall back to the menu */ } }
    const players = await api.get('/api/players');
    const last = +localStorage.getItem('hc-player');
    $('#player-list').innerHTML = players.map(p => `<button class="player-btn" data-id="${p.id}"><span>${esc(p.name)}${p.id === last ? ' <small>(last played)</small>' : ''}</span><small>LV ${p.level} · $${money(p.cash)}</small></button>`).join('')
      || '<p class="muted">No crew yet. Add yourself below.</p>';
    $('#player-list').querySelectorAll('.player-btn').forEach(b => b.onclick = () => this.loginStep(+b.dataset.id));
    $('#new-player').onsubmit = async (e) => {
      e.preventDefault();
      try { const r = await api.post('/api/players', { name: $('#new-name').value }); this.loginStep(r.id, true); }
      catch (err) { $('#login-err').textContent = err.message; }
    };
    setTimeout(() => $('#new-name').focus(), 100);
  },

  // After picking a player: reconnect LeetCode with the saved session, or ask for it.
  async loginStep(pid, isNew) {
    let lc;
    try { lc = await api.post(`/api/player/${pid}/leetcode`, { op: 'check' }); } catch (_) { lc = { check: 'unreachable', linked: false }; }
    if (lc.check === 'ok' || (lc.check === 'unreachable' && lc.linked)) {
      await this.enter(pid);
      this.lc = lc;
      if (lc.check === 'ok') this.toast(`LeetCode connected as ${lc.username}. Every vault you crack is synced.`, 'good', 3500);
      else this.toast("Couldn't reach LeetCode right now. Your solves are saved and sync when it's back.", '', 5000);
      return;
    }
    if (this.hasExt()) {   // logged in to leetcode.com in this browser? Then connect without asking.
      const r = await this.extCall({ type: 'connect', pid, interactive: false });
      if (r.ok) {
        await this.enter(pid);
        this.lc = r.lc;
        this.toast(`LeetCode connected as ${r.lc.username}. Every vault you crack is synced.`, 'good', 3500);
        return;
      }
    }
    const box = $('#lc-step');
    $('.login-box:not(#lc-step)').classList.add('hidden');
    box.classList.remove('hidden');
    const waiting = Object.values(lc.sync || {}).filter(x => x.status === 'waiting').length;
    box.innerHTML = `<h3>${lc.check === 'expired' ? 'Log back in to LeetCode' : 'Connect LeetCode'}</h3>
      <p class="muted">${lc.check === 'expired'
        ? `Your LeetCode session for <b>${esc(lc.username || '')}</b> expired.`
        : isNew ? 'Link your LeetCode account and every vault you crack is submitted to leetcode.com too.'
          : 'This crew member isn\'t linked to LeetCode yet.'}
      ${waiting ? `<b>${waiting}</b> solve${waiting === 1 ? ' is' : 's are'} waiting to sync.` : ''}</p><div id="lc-step-form"></div>`;
    this.lcForm($('#lc-step-form'), pid, async (r) => {
      box.classList.add('hidden'); $('.login-box:not(#lc-step)').classList.remove('hidden');
      await this.enter(pid);
      this.lc = r;
      this.toast(`LeetCode connected as ${r.username}. Syncing your cracked vaults.`, 'good', 4000);
    }, async () => {
      box.classList.add('hidden'); $('.login-box:not(#lc-step)').classList.remove('hidden');
      await this.enter(pid);
      this.toast('Playing without LeetCode for now. Your solves are kept and sync once you connect (Safehouse, J).', '', 5000);
    });
  },
  // The "Heist City: LeetCode Login" browser extension (extension/ in the repo) marks the page when installed.
  hasExt() { return document.documentElement.getAttribute('data-heist-lc') === '1'; },
  extCall(msg, ms = 20000) {
    return new Promise((resolve) => {
      const id = Math.random().toString(36).slice(2);
      const done = (r) => { removeEventListener('message', on); clearTimeout(t); resolve(r); };
      const on = (e) => { if (e.source === window && e.data?.source === 'heist-lc-ext' && e.data.id === id) done(e.data); };
      const t = setTimeout(() => done({ ok: false, error: "The LeetCode extension didn't answer. Try reloading the page." }), ms);
      addEventListener('message', on);
      window.postMessage({ source: 'heist-city', id, ...msg }, '*');
    });
  },
  // Connect form shared by the login screen and the Safehouse. onSkip is optional.
  lcForm(host, pid, onDone, onSkip) {
    const manual = `<div class="lc-manual">
      <input class="lc-session" placeholder="LEETCODE_SESSION cookie" autocomplete="off" spellcheck="false">
      <input class="lc-csrf" placeholder="csrftoken cookie" autocomplete="off" spellcheck="false">
      <div class="row"><button class="btn lc-go">Connect with cookies</button></div>
      <p class="muted">On leetcode.com (logged in): DevTools (F12) → Application → Cookies → https://leetcode.com, copy
      <b>LEETCODE_SESSION</b> and <b>csrftoken</b>.</p></div>`;
    const skip = onSkip ? '<button class="btn ghost lc-skip">Skip for now</button>' : '';
    host.innerHTML = this.hasExt()
      ? `<div class="lc-form"><div class="row"><button class="btn primary lc-auto">Log in with LeetCode</button>${skip}</div>
          <p class="muted lc-note">Opens leetcode.com if you aren't logged in there. After you log in, the game connects by itself and
          stays connected, even when LeetCode renews your session.</p>
          <details><summary>Paste cookies instead</summary>${manual}</details><div class="err"></div></div>`
      : `<div class="lc-form"><p><b>One-click login:</b> add the Heist City extension to Chrome, Edge, Brave or Arc (one time):</p>
          <ol class="lc-steps"><li>Open <code>chrome://extensions</code> and turn on <b>Developer mode</b>.</li>
          <li>Click <b>Load unpacked</b> and choose the <code>extension</code> folder inside your <code>leetcode-heist</code> folder.</li>
          <li>Come back here and reload the page.</li></ol>
          <div class="row"><button class="btn primary lc-reload">I installed it, reload</button>${skip}</div>
          <details><summary>Paste cookies instead</summary>${manual}</details><div class="err"></div></div>`;
    const err = host.querySelector('.err');
    host.querySelector('.lc-go').onclick = async () => {
      err.textContent = 'Checking with LeetCode...';
      try {
        const r = await api.post(`/api/player/${pid}/leetcode`, { op: 'link', session: host.querySelector('.lc-session').value, csrf: host.querySelector('.lc-csrf').value });
        err.textContent = '';
        onDone(r);
      } catch (e) { err.textContent = e.message; }
    };
    const reload = host.querySelector('.lc-reload');
    if (reload) reload.onclick = () => { localStorage.setItem('hc-player', pid); location.reload(); };
    const auto = host.querySelector('.lc-auto');
    if (auto) auto.onclick = async () => {
      err.textContent = '';
      auto.disabled = true;
      const r = await this.extCall({ type: 'connect', pid, interactive: true });
      if (r.ok) return onDone(r.lc);
      if (!r.waiting) { auto.disabled = false; err.textContent = r.error || "Couldn't connect."; return; }
      host.querySelector('.lc-note').innerHTML = '<b>Log in on the LeetCode tab that just opened.</b> This screen continues by itself once you\'re in.';
      const t0 = Date.now();
      const poll = setInterval(async () => {
        if (!host.isConnected || Date.now() - t0 > 15 * 60 * 1000) { clearInterval(poll); auto.disabled = false; return; }
        try {
          const lc = await api.get(`/api/player/${pid}/leetcode`);
          if (lc.linked && !lc.expired) { clearInterval(poll); onDone(lc); }
        } catch (_) { /* keep waiting */ }
      }, 2000);
    };
    if (onSkip) host.querySelector('.lc-skip').onclick = onSkip;
  },
  // Silent reconnect (hot reload): only speaks up if the session expired.
  async checkLeetCode() {
    try {
      this.lc = await api.post(`/api/player/${this.pid}/leetcode`, { op: 'check' });
      if (this.lc.check !== 'ok' && this.lc.check !== 'unreachable' && this.hasExt()) {
        const r = await this.extCall({ type: 'connect', pid: this.pid, interactive: false });
        if (r.ok) { this.lc = r.lc; return; }
      }
      if (this.lc.check === 'expired') this.toast('Your LeetCode session expired. Log back in from the Safehouse (J); your solves wait until then.', 'bad', 6000);
    } catch (_) { /* offline: try again next login */ }
  },

  async enter(pid) {
    this.pid = pid;
    localStorage.setItem('hc-player', pid);
    await this.refresh();
    $('#login').classList.add('hidden');
    $('#hud').classList.remove('hidden');
    this.world = buildWorld(this.cityProblems());
    this.game = new Game($('#game'), $('#minimap'), this.world, this.hooks());
    const s = this.state.player.state;
    if (s.pos && !this.game.blocked(s.pos.x, s.pos.y, 11)) { this.game.player.x = s.pos.x; this.game.player.y = s.pos.y; this.game.cam.x = s.pos.x; this.game.cam.y = s.pos.y; }
    if (s.waypoint && this.world.jobs[s.waypoint]) this.game.waypoint = s.waypoint;
    this.mission = new Mission(this);
    $('#m-submit-ico').innerHTML = icon('coin', 2);
    $('#splash-ico').innerHTML = icon('coin', 5);
    this.safeEditor = new CodeEditor($('#safe-editor'), { readOnly: true });
    this.wire();
    this.updateHUD();
    this.game.setPaused(false);
    if (!this.state.player.total_heists) this.toast('Welcome to Heist City. Walk up to a glowing door and press E to case the job.', 'good', 6000);
    else if (this.state.daily && !this.state.solved[this.state.daily]) this.toast(`Daily contract: ${this.problem(this.state.daily).title} pays double today.`, 'good', 5000);
    setInterval(() => this.saveState(), 15000);
    this.watchForUpdates();
    addEventListener('pagehide', () => api.beacon(`/api/player/${this.pid}/state`, { state: this.snapshot() }));
    this.gpsLoop();
  },

  // Hot reload: when the game's files change on the server, refresh as soon as it's safe.
  async watchForUpdates() {
    let base = null;
    try { base = (await api.get('/api/version')).version; } catch (_) { return; }
    setInterval(async () => {
      try {
        const v = (await api.get('/api/version')).version;
        if (v !== base && !this.updatePending) {
          this.updatePending = true;
          if (this.overlays.length) this.toast('Update downloaded. It applies when you leave this screen.', 'good', 5000);
          this.applyUpdateIfSafe();
        }
      } catch (_) { /* server restarting */ }
    }, 3000);
  },
  applyUpdateIfSafe() {
    if (!this.updatePending || this.overlays.length) return;
    this.mission?.flushSave();
    api.beacon(`/api/player/${this.pid}/state`, { state: this.snapshot() });
    sessionStorage.setItem('hc-autologin', this.pid);
    setTimeout(() => location.reload(), 300);
  },

  async refresh() {
    this.state = await api.get(`/api/player/${this.pid}?day=${today()}`);
    const st = this.state.player.state;
    st.equipped ||= { outfit: 'fit_classic' };
    st.prefs ||= {};
  },
  problem(id) { return this.meta.problems.find(p => p.id === id); },
  // Problems that get a building: everything except retired Hards you haven't cracked
  cityProblems() { return this.meta.problems.filter(p => !p.hideUnlessSolved || this.state?.solved[p.id]); },
  langName(id) { return this.meta.languages.find(l => l.id === id)?.name || id; },
  prefs() { return this.state.player.state.prefs; },
  setPref(k, v) { this.state.player.state.prefs[k] = v; this.saveState(); },
  equipped() { return this.state.player.state.equipped; },
  snapshot() {
    const g = this.game, st = this.state.player.state;
    return { ...st, pos: { x: Math.round(g.player.x), y: Math.round(g.player.y) }, waypoint: g.waypoint };
  },
  saveState() {
    if (!this.game) return;
    const snap = this.snapshot();
    const key = JSON.stringify(snap);
    if (key === this.lastSaved) return;
    this.lastSaved = key;
    api.post(`/api/player/${this.pid}/state`, { state: snap }).catch(() => {});
  },

  hooks() {
    return {
      interact: (lot) => {
        sfx.play('click');
        if (lot.kind === 'job') this.mission.open(lot.problem.id);
        else if (lot.kind === 'safehouse') this.openSafehouse();
        else if (lot.kind === 'garage') this.openShop();
      },
      setPrompt: (lot) => {
        const el = $('#prompt');
        if (!lot) { el.classList.add('hidden'); return; }
        el.classList.remove('hidden');
        if (lot.kind === 'job') {
          const st = this.status(lot.problem.id);
          const tag = st.state === 'cracked' ? ' · cracked ✓' : st.state === 'rematch' ? ' · rematch ↻' : st.daily ? ' · ★ daily x2' : '';
          el.innerHTML = `<kbd>E</kbd> Case the joint: <b>${esc(lot.problem.title)}</b> <span class="diff ${lot.problem.difficulty}">${lot.problem.difficulty}</span>${tag}`;
        } else el.innerHTML = lot.kind === 'safehouse' ? '<kbd>E</kbd> Enter the <b>Safehouse</b>' : '<kbd>E</kbd> Enter the <b>Garage</b>';
      },
      status: (id) => this.status(id),
      heat: () => this.state.player.heat,
      vehicle: () => { const v = this.equipped().vehicle; return v && this.state.player.items.includes(v) ? this.shopById[v] : null; },
      outfitColor: () => this.shopById[this.equipped().outfit]?.color || '#6c7a89',
      trailColor: () => { const t = this.equipped().trail; return t && this.state.player.items.includes(t) ? this.shopById[t].color : null; },
      toast: (m) => this.toast(m),
      sound: (n) => sfx.play(n),
      openMap: () => this.openMap(),
      openSafehouse: () => this.openSafehouse(),
      openShop: () => this.openShop(),
    };
  },
  status(id) {
    const s = this.state.solved[id];
    return { state: s ? (s.rematch ? 'rematch' : 'cracked') : 'open', daily: this.state.daily === id };
  },

  // ------------------------------------------------------------ overlays
  openOverlay(id) {
    if (!this.overlays.includes(id)) this.overlays.push(id);
    $('#' + id).classList.remove('hidden');
    this.game?.setPaused(true);
    this.saveState();
  },
  closeOverlay(id) {
    if (id === 'mission') this.mission.flushSave();
    $('#' + id).classList.add('hidden');
    this.overlays = this.overlays.filter(x => x !== id);
    if (!this.overlays.length) this.game?.setPaused(false);
    this.applyUpdateIfSafe();
  },
  wire() {
    document.querySelectorAll('[data-close]').forEach(b => b.onclick = () => this.closeOverlay(b.closest('.overlay').id));
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || !this.overlays.length) return;
      const top = this.overlays[this.overlays.length - 1];
      if (top === 'splash') return this.closeSplash();
      this.closeOverlay(top);
    });
    $('#splash-ok').onclick = () => this.closeSplash();
    const mb = $('#mute-btn');
    const paint = () => { mb.innerHTML = sfx.muted ? icon('mute', 3) : icon('sound', 3); };
    paint();
    mb.onclick = () => { sfx.toggle(); paint(); };
    $('#bigmap').onclick = (e) => {
      const r = e.target.getBoundingClientRect();
      const id = this.game.jobAt(e.target, e.clientX - r.left, e.clientY - r.top);
      if (id) this.setWaypoint(id);
    };
  },

  // ------------------------------------------------------------ HUD
  updateHUD() {
    const p = this.state.player;
    $('#hud-player').textContent = p.name;
    $('#hud-title').textContent = p.title;
    $('#hud-level').textContent = p.level;
    const span = p.next_xp - p.level_xp;
    $('#hud-xp').style.width = `${Math.min(100, ((p.xp - p.level_xp) / span) * 100)}%`;
    $('#hud-xptext').textContent = `${p.xp - p.level_xp}/${span} XP`;
    $('#hud-cash').textContent = money(p.cash);
    const sk = $('#hud-streak');
    sk.innerHTML = icon('fire', 3) + ` ${p.streak} day${p.streak === 1 ? '' : 's'}${p.active_today ? '' : p.streak ? ' · solve one today!' : ''}`;
    sk.classList.toggle('cold', !p.active_today);
    $('#hud-heat').innerHTML = '<b>' + '★'.repeat(p.heat) + '</b>' + '☆'.repeat(5 - p.heat);
    const d = this.state.daily && this.problem(this.state.daily);
    $('#hud-daily').textContent = d ? `★ Daily contract: ${d.title}${this.state.solved[d.id] ? ' ✓' : ' (x2 pay)'}` : '';
    const total = this.cityProblems().length, solved = Object.keys(this.state.solved).length;
    $('#hud-progress').textContent = `${solved}/${total} vaults cracked`;
  },
  gpsLoop() {
    const g = this.game, el = $('#gps');
    setInterval(() => {
      const info = g.gpsInfo();
      if (!info) { el.classList.add('hidden'); return; }
      el.classList.remove('hidden');
      el.querySelector('.gps-arrow').style.transform = `rotate(${info.angle}rad)`;
      const pr = info.lot.problem;
      el.querySelector('.gps-text').textContent = info.dist < 90 ? `Arrived: ${pr.title}` : `${pr.title} · ${Math.round(info.dist / 10)} m`;
    }, 100);
  },
  toast(msg, kind = '', ms = 3200) {
    const t = $('#toast');
    t.textContent = msg; t.className = 'toast frame ' + kind;
    clearTimeout(this.toastT);
    this.toastT = setTimeout(() => t.classList.add('hidden'), ms);
  },

  // ------------------------------------------------------------ results
  async afterSubmit(res, problem) {
    const rw = res.reward, oldHeat = this.state.player.heat;
    if (res.leetcode === 'queued') this.watchLeetCode(problem);
    else if (res.leetcode === 'waiting') setTimeout(() => this.toast(this.lc?.linked
      ? 'Saved for LeetCode: it syncs as soon as you log back in to LeetCode (Safehouse, J).'
      : 'Saved for LeetCode: connect your account in the Safehouse (J) and it syncs.', '', 4500), 2500);
    await this.refresh();
    this.updateHUD();
    this.mission.renderStash();
    if (res.status === 'accepted') {
      if (rw.kind === 'first') this.pendingCase = problem.id;
      if (rw.cash > 0 || rw.xp > 0) this.showSplash(rw, problem);
      else this.toast(rw.notes?.[0] || 'Solution saved', 'good');
      if (this.game.waypoint === problem.id) this.game.waypoint = null;
    } else if (rw.heat > oldHeat) {
      sfx.play('siren');
      this.toast(rw.heat >= 2 ? `Heat level ${rw.heat}: the cops are on your tail. A clean solve shakes them off.` : 'Failed attempt. Heat is rising.', 'bad');
      if (rw.heat >= 2 && rw.heat > oldHeat) { const b = $('#busted'); b.classList.remove('hidden'); b.style.animation = 'none'; void b.offsetWidth; b.style.animation = ''; setTimeout(() => b.classList.add('hidden'), 1600); }
    }
  },
  showSplash(rw, problem) {
    this.openOverlay('splash');
    $('#splash-title').textContent = `${problem.title} · ${this.langName(this.mission.lang)}`;
    $('#splash-notes').innerHTML = (rw.notes || []).map(n => `<li>${esc(n)}</li>`).join('');
    const lv = $('#splash-level');
    if (rw.level_up) { lv.classList.remove('hidden'); lv.textContent = `LEVEL UP! You're now level ${rw.level_up}: ${rw.title}`; }
    else lv.classList.add('hidden');
    sfx.play('cash');
    if (rw.level_up) setTimeout(() => sfx.play('level'), 700);
    const t0 = performance.now();
    const tick = (t) => {
      const k = Math.min(1, (t - t0) / 900), e = 1 - Math.pow(1 - k, 3);
      $('#splash-cash').textContent = money(Math.round(rw.cash * e));
      $('#splash-xp').textContent = Math.round(rw.xp * e);
      if (k < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  },
  closeSplash() {
    this.closeOverlay('splash');
    this.closeOverlay('mission');
    if (this.pendingCase) {
      const id = this.pendingCase;
      this.pendingCase = null;
      setTimeout(() => { this.game.celebrate(id); sfx.play('closed'); }, 250);
    }
  },

  // ------------------------------------------------------------ map
  setWaypoint(id) {
    this.game.waypoint = this.game.waypoint === id ? null : id;
    this.renderMapList();
    this.game.renderBigMap($('#bigmap'));
    this.saveState();
  },
  openMap() {
    this.openOverlay('map');
    this.renderMapList();
    requestAnimationFrame(() => this.game.renderBigMap($('#bigmap')));
  },
  renderMapList() {
    const box = $('#map-list');
    let h = '';
    for (const d of this.world.districts) {
      if (d.hub) continue;
      const done = d.items.filter(p => this.state.solved[p.id]).length;
      h += `<div class="district"><h4 style="color:${d.color}">${esc(d.name)} <span class="muted">${done}/${d.items.length}</span></h4>`;
      for (const p of d.items) {
        const st = this.status(p.id);
        const icon = st.state === 'cracked' ? '✓' : st.state === 'rematch' ? '↻' : st.daily ? '★' : '$';
        const col = st.state === 'cracked' ? P.silver : st.state === 'rematch' ? P.pink : st.daily ? P.yellow : DIFF_COLOR[p.difficulty];
        h += `<div class="job ${this.game.waypoint === p.id ? 'target' : ''}" data-id="${p.id}"><span class="st" style="color:${col}">${icon}</span>` +
          `<span class="nm">${esc(p.title)}</span><span class="diff ${p.difficulty}">${p.difficulty[0]}</span><span class="cab" data-cab="${p.id}" title="Take a cab there ($50)">cab $50</span></div>`;
      }
      h += '</div>';
    }
    box.innerHTML = h;
    box.querySelectorAll('.job').forEach(el => el.onclick = async (e) => {
      const id = el.dataset.id;
      if (e.target.dataset.cab) {
        try {
          await api.post(`/api/player/${this.pid}/cab`, {});
          this.state.player.cash -= 50; this.updateHUD();
          this.game.teleportTo(this.world.jobs[id]);
          this.closeOverlay('map');
          this.toast(`Cab dropped you at ${this.problem(id).title}.`);
        } catch (err) { this.toast(err.message, 'bad'); }
        return;
      }
      this.setWaypoint(id);
      if (this.game.waypoint) { this.closeOverlay('map'); this.toast(`GPS set: ${this.problem(id).title}`); }
    });
  },

  // ------------------------------------------------------------ LeetCode sync
  async loadLeetCode() {
    try { this.lc = await api.get(`/api/player/${this.pid}/leetcode`); } catch (_) { this.lc = this.lc || { linked: false, sync: {} }; }
    return this.lc;
  },
  // After a crack: wait for LeetCode's verdict and say what it was
  async watchLeetCode(problem) {
    const t0 = Date.now();
    while (Date.now() - t0 < 5 * 60 * 1000) {
      await new Promise(r => setTimeout(r, 3000));
      const st = (await this.loadLeetCode()).sync[problem.id];
      if (!st || st.status === 'queued' || st.status === 'submitting') continue;
      if (st.status === 'waiting') { this.toast('LeetCode session expired. This solve is saved and syncs when you log back in (Safehouse, J).', 'bad', 6000); return; }
      if (st.status === 'accepted') this.toast(`LeetCode: ${problem.title} accepted (${st.message.replace(/^Accepted · /, '')})`, 'good', 4500);
      else if (st.status === 'skipped') this.toast(`LeetCode: skipped ${problem.title}. ${st.message}`, '', 4500);
      else this.toast(`LeetCode didn't take ${problem.title}: ${st.message.split('\n')[0]}`, 'bad', 6000);
      if (this.overlays.includes('safehouse')) this.openSafehouse();
      return;
    }
  },
  lcBadge(id) {
    const st = this.lc?.sync?.[id];
    if (!st) return '';
    const label = { accepted: 'LC ✓', rejected: 'LC ✗', error: 'LC !', queued: 'LC …', submitting: 'LC …', skipped: 'LC –', waiting: 'LC ⏸' }[st.status] || 'LC';
    return `<span class="lc-badge lc-${st.status}" title="${esc(st.message || st.status)}">${label}</span>`;
  },
  async renderLeetCode() {
    const box = $('#safe-lc'), lc = await this.loadLeetCode();
    const n = (k) => Object.values(lc.sync).filter(x => x.status === k).length;
    const pending = n('queued') + n('submitting');
    const reconnect = () => this.lcForm($('#lc-reform'), this.pid, (r) => {
      this.lc = r; this.toast(`LeetCode connected as ${r.username}. Syncing now.`, 'good'); this.openSafehouse(); this.pollLeetCodeQueue();
    });
    if (!lc.linked || lc.expired) {
      box.innerHTML = `<span class="lc-title">LeetCode</span><span class="muted">${lc.expired
        ? `Session for <b>${esc(lc.username || '')}</b> expired. Paste fresh cookies to keep syncing.`
        : 'Not connected. Connect and every vault you crack is submitted to leetcode.com too.'}</span>
        ${n('waiting') ? `<span class="lc-waiting">${n('waiting')} waiting to sync</span>` : ''}<div id="lc-reform"></div>`;
      reconnect();
      return;
    }
    box.innerHTML = `<span class="lc-title">LeetCode</span>
      <span>Connected as <b>${esc(lc.username || '?')}</b>${lc.premium ? ' (Premium)' : ''}: every crack is synced</span>
      <span class="lc-accepted">${n('accepted')} on LeetCode</span>${pending ? `<span class="lc-queued">${pending} in line</span>` : ''}
      ${n('error') ? `<span class="lc-error">${n('error')} couldn't sync</span>` : ''}
      ${n('rejected') ? `<span class="lc-rejected">${n('rejected')} rejected by LeetCode</span>` : ''}
      <button class="btn small ghost" id="lc-unlink">Disconnect</button>`;
    $('#lc-unlink').onclick = async () => {
      if (this.hasExt()) await this.extCall({ type: 'forget', pid: this.pid }, 3000);   // or it would log straight back in
      this.lc = await api.post(`/api/player/${this.pid}/leetcode`, { op: 'unlink' });
      this.openSafehouse();
    };
    if (pending) this.pollLeetCodeQueue();
  },
  pollLeetCodeQueue() {
    if (this.lcPoll) return;
    this.lcPoll = setInterval(async () => {
      const lc = await this.loadLeetCode();
      const busy = Object.values(lc.sync).some(x => x.status === 'queued' || x.status === 'submitting');
      if (this.overlays.includes('safehouse')) this.openSafehouse(true);
      if (!busy) { clearInterval(this.lcPoll); this.lcPoll = null; }
    }, 4000);
  },

  // ------------------------------------------------------------ safehouse
  openSafehouse(keepSelection) {
    if (!this.overlays.includes('safehouse')) this.openOverlay('safehouse');
    this.renderLeetCode().then(() => this.renderSafeList(keepSelection));
    const p = this.state.player, solved = this.state.solved;
    const langs = new Set(); Object.values(solved).forEach(s => Object.keys(s.langs).forEach(l => langs.add(l)));
    const byDiff = { Easy: 0, Medium: 0, Hard: 0 };
    Object.keys(solved).forEach(id => { const pr = this.problem(id); if (pr) byDiff[pr.difficulty]++; });
    const stat = (v, k) => `<div class="stat"><b>${v}</b><span>${k}</span></div>`;
    $('#safe-stats').innerHTML = stat(`LV ${p.level}`, p.title) + stat('$' + money(p.cash), 'cash') +
      stat(`${Object.keys(solved).length}/${this.cityProblems().length}`, 'vaults cracked') +
      stat(`${byDiff.Easy} / ${byDiff.Medium} / ${byDiff.Hard}`, 'easy / med / hard') +
      stat(`${icon('fire', 4)}${p.streak}`, 'day streak') + stat(p.total_heists, 'paid heists') + stat(langs.size, 'languages used');
  },
  renderSafeList(keepSelection) {
    const solved = this.state.solved;
    const list = $('#safe-list');
    const ids = Object.keys(solved).sort((a, b) => (solved[b].last_at || 0) - (solved[a].last_at || 0));
    list.innerHTML = ids.length ? ids.map(id => {
      const pr = this.problem(id) || { title: id, difficulty: 'Medium' };
      return `<div class="job" data-id="${id}"><span class="st" style="color:${solved[id].rematch ? P.pink : P.green}">${solved[id].rematch ? '↻' : '✓'}</span>` +
        `<span class="nm">${esc(pr.title)}${this.lcBadge(id)}</span><span class="diff ${pr.difficulty}">${pr.difficulty[0]}</span></div>`;
    }).join('') : '<p class="muted" style="padding:10px">No loot yet. Go crack something.</p>';
    list.querySelectorAll('.job').forEach(el => el.onclick = () => this.showLoot(el.dataset.id));
    if (keepSelection && this.lootId && solved[this.lootId]) return this.showLoot(this.lootId, this.lootLang);
    $('#safe-title').textContent = 'Pick a heist on the left to see your solution.';
    this.safeEditor.setValue('', 'python');
    if (ids[0]) this.showLoot(ids[0]);
  },
  showLoot(id, lang) {
    const s = this.state.solved[id];
    const langs = Object.keys(s.langs);
    lang = lang || langs[0];
    this.lootId = id; this.lootLang = lang;
    const v = s.langs[lang];
    const pr = this.problem(id);
    $('#safe-title').innerHTML = `<b>${esc(pr?.title || id)}</b> ` + langs.map(l => `<span class="langchip ${l === lang ? 'on' : ''}" data-l="${l}">${esc(this.langName(l))}</span>`).join('') +
      `<span class="muted" style="margin-left:auto;font-size:12px">${new Date(v.at * 1000).toLocaleDateString()}${s.rematch ? ' · rematch ready' : ''}</span>`;
    $('#safe-title').querySelectorAll('.langchip').forEach(c => c.onclick = () => this.showLoot(id, c.dataset.l));
    const st = this.lc?.sync?.[id];
    if (this.lc?.linked || st) {
      const txt = !st ? 'Not on LeetCode yet.' : { accepted: 'On LeetCode: ', rejected: 'LeetCode rejected it: ', error: 'Sync failed: ',
        queued: 'Waiting to go to LeetCode', submitting: 'LeetCode is judging it...', skipped: 'Skipped: ', waiting: '' }[st.status] + (['queued', 'submitting'].includes(st.status) ? '' : st.message);
      const again = this.lc?.linked && !this.lc.expired && st && ['rejected', 'error'].includes(st.status);
      $('#safe-title').insertAdjacentHTML('beforeend', `<div class="lc-line ${st ? 'lc-' + st.status : 'muted'}" style="flex-basis:100%">${esc(txt)}` +
        (st ? ` <span class="muted">(${esc(this.langName(st.lang))})</span>` : '') + (again ? ' <button class="btn small" id="lc-one">Send again</button>' : '') + '</div>');
      if (again) $('#lc-one').onclick = async () => {
        this.lc = await api.post(`/api/player/${this.pid}/leetcode`, { op: 'retry', problem: id });
        this.showLoot(id, lang); this.pollLeetCodeQueue();
      };
    }
    this.safeEditor.setValue(v.code, lang);
    document.querySelectorAll('#safe-list .job').forEach(el => el.classList.toggle('target', el.dataset.id === id));
  },

  // ------------------------------------------------------------ shop
  openShop() {
    this.openOverlay('shop');
    this.renderShop();
  },
  renderShop() {
    const p = this.state.player, eq = this.equipped();
    $('#shop-cash').textContent = money(p.cash);
    const icoName = { vehicle: 'car', outfit: 'shirt', trail: 'spark' };
    $('#shop-list').innerHTML = this.meta.shop.map(it => {
      const own = p.items.includes(it.id) || it.price === 0;
      const on = eq[it.kind] === it.id;
      const btn = on ? `<button class="btn small" data-unequip="${it.kind}">Equipped${it.kind === 'outfit' ? '' : ' · remove'}</button>`
        : own ? `<button class="btn small primary" data-equip="${it.id}">Equip</button>`
          : `<button class="btn small" data-buy="${it.id}" ${p.cash < it.price ? 'disabled' : ''}>Buy</button>`;
      return `<div class="item ${on ? 'equipped' : ''}"><div class="sw" style="background:var(--navy)">${icon(icoName[it.kind], 4, '', it.kind === 'trail' ? { Y: it.color } : { B: it.color, C: it.color })}</div>` +
        `<h4>${esc(it.name)}</h4><p>${esc(it.desc)}${it.speed ? ` Top speed x${it.speed}.` : ''}</p>` +
        `<div style="display:flex;justify-content:space-between;align-items:center"><span class="price">${own ? 'owned' : '$' + money(it.price)}</span>${btn}</div></div>`;
    }).join('');
    const box = $('#shop-list');
    box.querySelectorAll('[data-buy]').forEach(b => b.onclick = async () => {
      try {
        await api.post(`/api/player/${this.pid}/buy`, { item: b.dataset.buy });
        await this.refresh();
        const it = this.shopById[b.dataset.buy];
        this.equip(it);
        sfx.play('cash');
        this.toast(`Bought ${it.name}${it.kind === 'vehicle' ? '. Press F to ride.' : '.'}`, 'good');
      } catch (e) { this.toast(e.message, 'bad'); }
    });
    box.querySelectorAll('[data-equip]').forEach(b => b.onclick = () => this.equip(this.shopById[b.dataset.equip]));
    box.querySelectorAll('[data-unequip]').forEach(b => b.onclick = () => {
      const k = b.dataset.unequip; if (k === 'outfit') return;
      delete this.equipped()[k];
      if (k === 'vehicle' && this.game.player.inCar) this.game.toggleCar();
      if (k === 'vehicle') this.game.car = null;
      this.saveState(); this.renderShop();
    });
  },
  equip(it) {
    this.equipped()[it.kind] = it.id;
    if (it.kind === 'vehicle' && this.game.car) {
      const c = this.game.car;
      c.id = it.id; c.color = it.color; c.max = 260 + it.speed * 190;
    }
    this.saveState();
    this.updateHUD();
    this.renderShop();
  },
};

window.HeistCity = App;
App.start().catch((e) => { document.body.insertAdjacentHTML('beforeend', `<div class="toast bad">Could not start: ${esc(e.message)}</div>`); });
