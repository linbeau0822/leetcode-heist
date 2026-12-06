// The open-world engine, 8-bit edition: the world is drawn into a low-res buffer
// (1 pixel = 4 world units) and scaled up with nearest-neighbour filtering.
import { BLOCK, ROAD, SIDE, CELL, DIFF_COLOR, STATUS_COLOR, roadX, solidsNear, route, rng } from './world.js';
import { P, dark, drawText, wrapText, personSprite, carSprite, copSprite, treeSprite, lightPool, dirIndex } from './pixel.js';
import { drawCrimeScene, drawDoorTape, drawBusiness, neonSign, caseClosed, business } from './scenes.js';

const TAU = Math.PI * 2;
const S = 0.25; // screen pixels per world unit (before upscaling)
const NPC_COLORS = [P.silver, P.blue, P.red, P.orange, P.teal, P.lavender, P.white, P.cobalt, P.lime, P.pink, P.tan];
const HAIR = [P.wine, P.ink, P.brown, P.orange, P.black, P.cream];
const FIREWORK = [P.yellow, P.pink, P.blue, P.green, P.orange, P.white, P.red, P.lime];

// Short district names for the map, so labels fit inside narrow districts
const MAP_LABEL = { 'Arrays & Hashing': 'Arrays', 'Two Pointers': 'Pointers', 'Sliding Window': 'Sliding', 'Binary Search': 'B-Search',
  'Linked List': 'Link List',
  'Backtracking': 'Backtrack', '1-D Dynamic Programming': '1-D DP', '2-D Dynamic Programming': '2-D DP',
  'Bit Manipulation': 'Bits', 'Math & Geometry': 'Math' };

export class Game {
  constructor(canvas, minimap, world, hooks) {
    this.c = canvas; this.ctx = canvas.getContext('2d');
    this.buf = document.createElement('canvas'); this.b = this.buf.getContext('2d');
    this.mm = minimap; this.mctx = minimap.getContext('2d');
    this.world = world; this.h = hooks;
    this.keys = new Set();
    this.paused = true;
    this.t = 0;
    this.player = { x: world.spawn.x, y: world.spawn.y, angle: -Math.PI / 2, walk: 0, inCar: false };
    this.car = null;
    this.cam = { x: this.player.x, y: this.player.y };
    this.trail = [];
    this.police = [];
    this.waypoint = null;
    this.near = null;
    this.shake = 0;
    this.celebrations = {};
    this.particles = [];
    this.makeTraffic();
    this.makePatterns();
    this.resize();
    window.addEventListener('resize', () => this.resize());
    window.addEventListener('blur', () => this.keys.clear());
    window.addEventListener('keydown', (e) => this.onKey(e, true));
    window.addEventListener('keyup', (e) => this.onKey(e, false));
    this.renderMinimapBg();
    this.last = performance.now();
    requestAnimationFrame((t) => this.frame(t));
  }

  // ------------------------------------------------------------ setup
  resize() {
    const dpr = window.devicePixelRatio || 1;
    this.c.width = Math.round(innerWidth * dpr); this.c.height = Math.round(innerHeight * dpr);
    const base = Math.max(2, Math.min(6, Math.round(innerHeight / 280)));
    this.px = Math.max(1, Math.round(base * dpr));
    document.documentElement.style.setProperty('--px', `${this.px / dpr}px`);
    this.buf.width = Math.ceil(this.c.width / this.px); this.buf.height = Math.ceil(this.c.height / this.px);
    this.ctx.imageSmoothingEnabled = false; this.b.imageSmoothingEnabled = false;
  }
  makePatterns() {
    const tile = (w, h, draw) => { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d')); return this.b.createPattern(c, 'repeat'); };
    this.grass = tile(8, 8, (x) => { x.fillStyle = P.forest; x.fillRect(0, 0, 8, 8); x.fillStyle = P.jade; [[1, 1], [5, 3], [2, 6], [6, 7], [4, 0]].forEach(([a, b]) => x.fillRect(a, b, 1, 1)); x.fillStyle = P.teal; [[3, 4], [7, 1], [0, 5]].forEach(([a, b]) => x.fillRect(a, b, 1, 1)); });
    this.walk = tile(8, 8, (x) => { x.fillStyle = P.slate; x.fillRect(0, 0, 8, 8); x.fillStyle = P.plumgray; x.fillRect(0, 7, 8, 1); x.fillRect(7, 0, 1, 8); x.fillStyle = P.tan; x.fillRect(0, 0, 1, 1); });
    this.grime = tile(4, 4, (x) => { x.fillStyle = P.black; x.fillRect(0, 0, 1, 1); x.fillRect(2, 2, 1, 1); x.fillRect(3, 0, 1, 1); });
    this.dirt = tile(4, 4, (x) => { x.fillStyle = P.ink; x.fillRect(0, 0, 4, 4); x.fillStyle = P.black; x.fillRect(0, 0, 1, 1); x.fillRect(2, 2, 1, 1); x.fillRect(1, 3, 1, 1); x.fillRect(3, 1, 1, 1); });
    this.lawn = tile(8, 8, (x) => { x.fillStyle = P.green; x.fillRect(0, 0, 8, 8); x.fillStyle = P.lime; [[1, 2], [5, 6], [6, 1], [2, 5]].forEach(([a, b]) => x.fillRect(a, b, 1, 1)); x.fillStyle = P.jade; [[3, 0], [0, 6], [7, 4]].forEach(([a, b]) => x.fillRect(a, b, 1, 1)); });
    this.lot = tile(8, 8, (x) => { x.fillStyle = P.midnight; x.fillRect(0, 0, 8, 8); x.fillStyle = P.navy; x.fillRect(3, 3, 1, 1); });
  }
  makeTraffic() {
    const w = this.world, R = rng(42);
    const n = Math.min(70, Math.round((w.cols + 1) * (w.rows + 1) * 0.9));
    this.npcs = Array.from({ length: n }, () => {
      const i = Math.floor(R() * (w.cols + 1)), j = Math.floor(R() * (w.rows + 1));
      const c = { i, j, ti: i, tj: j, p: 1, speed: 90 + R() * 90, color: NPC_COLORS[Math.floor(R() * NPC_COLORS.length)], x: roadX(i), y: roadX(j), angle: 0 };
      this.pickNext(c, R);
      return c;
    });
    const lots = w.lots.filter(l => l.kind !== 'park');
    this.peds = Array.from({ length: Math.min(140, lots.length * 2) }, () => {
      const l = lots[Math.floor(R() * lots.length)];
      return { l, s: R() * 4, speed: (0.03 + R() * 0.05) * (R() < 0.5 ? 1 : -1), color: NPC_COLORS[Math.floor(R() * NPC_COLORS.length)],
        hair: HAIR[Math.floor(R() * HAIR.length)], x: 0, y: 0, a: 0, ph: R() };
    });
    this.rand = R;
  }
  pickNext(c, R) {
    const w = this.world;
    const opts = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([dx, dy]) => {
      const ni = c.ti + dx, nj = c.tj + dy;
      return ni >= 0 && nj >= 0 && ni <= w.cols && nj <= w.rows && !(ni === c.i && nj === c.j);
    });
    const [dx, dy] = opts[Math.floor(R() * opts.length)] || [0, 0];
    c.i = c.ti; c.j = c.tj; c.ti += dx; c.tj += dy; c.p = 0;
  }

  // ------------------------------------------------------------ input
  onKey(e, down) {
    if (this.paused) return;
    const tag = (e.target && e.target.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    const k = e.code;
    if (down) {
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'].includes(k)) e.preventDefault();
      if (!this.keys.has(k)) {
        if (k === 'KeyE' || k === 'Enter') this.near && this.h.interact(this.near);
        if (k === 'KeyF') this.toggleCar();
        if (k === 'KeyM') this.h.openMap();
        if (k === 'KeyJ') this.h.openSafehouse();
        if (k === 'KeyB') this.h.openShop();
      }
      this.keys.add(k);
    } else this.keys.delete(k);
  }
  setPaused(p) { this.paused = p; this.keys.clear(); }
  axis(neg, pos) { return (pos.some(k => this.keys.has(k)) ? 1 : 0) - (neg.some(k => this.keys.has(k)) ? 1 : 0); }

  toggleCar() {
    const v = this.h.vehicle();
    const p = this.player;
    if (p.inCar) {
      const c = this.car;
      p.inCar = false;
      const side = c.angle + Math.PI / 2;
      for (const d of [26, -26, 40, -40]) {
        const nx = c.x + Math.cos(side) * d, ny = c.y + Math.sin(side) * d;
        if (!this.blocked(nx, ny, 10)) { p.x = nx; p.y = ny; break; }
      }
      c.speed = 0;
      return;
    }
    if (!v) { this.h.toast('No ride yet. Buy one at the Garage (B).'); return; }
    if (this.car && Math.hypot(this.car.x - p.x, this.car.y - p.y) < 90 && this.car.id === v.id) {
      p.inCar = true;
    } else {
      this.car = { id: v.id, x: p.x, y: p.y, angle: p.angle, speed: 0, color: v.color, max: 260 + v.speed * 190 };
      p.inCar = true;
      this.h.toast(`${v.name} pulled up.`);
    }
  }

  // ------------------------------------------------------------ physics
  blocked(x, y, r) {
    const w = this.world;
    if (x < r || y < r || x > w.W - r || y > w.H - r) return true;
    for (const b of solidsNear(w, x, y)) {
      if (x > b.x - r && x < b.x + b.w + r && y > b.y - r && y < b.y + b.h + r) return true;
    }
    return false;
  }
  move(o, dx, dy, r) {
    if (this.blocked(o.x, o.y, r)) { o.x += dx; o.y += dy; return false; }
    let hit = false;
    if (!this.blocked(o.x + dx, o.y, r)) o.x += dx; else hit = true;
    if (!this.blocked(o.x, o.y + dy, r)) o.y += dy; else hit = true;
    return hit;
  }

  update(dt) {
    this.t += dt;
    const p = this.player;
    const ax = this.axis(['KeyA', 'ArrowLeft'], ['KeyD', 'ArrowRight']);
    const ay = this.axis(['KeyW', 'ArrowUp'], ['KeyS', 'ArrowDown']);
    let moving = false;
    if (!this.paused) {
      if (p.inCar && this.car) {
        const c = this.car;
        const thr = -ay;
        if (thr > 0) c.speed += (c.speed < 0 ? 900 : 420) * dt;
        else if (thr < 0) c.speed -= (c.speed > 0 ? 900 : 300) * dt;
        else c.speed *= Math.max(0, 1 - 2.4 * dt);
        if (this.keys.has('Space')) c.speed *= Math.max(0, 1 - 6 * dt);
        c.speed = Math.max(-c.max * 0.35, Math.min(c.max, c.speed));
        const steer = ax * Math.max(-1, Math.min(1, c.speed / 160));
        c.angle += steer * 2.8 * dt;
        const hit = this.move(c, Math.cos(c.angle) * c.speed * dt, Math.sin(c.angle) * c.speed * dt, 15);
        if (hit && Math.abs(c.speed) > 120) { this.shake = Math.min(4, Math.abs(c.speed) / 150); this.h.sound('bump'); }
        if (hit) c.speed *= -0.25;
        p.x = c.x; p.y = c.y; p.angle = c.angle;
        moving = Math.abs(c.speed) > 5;
      } else if (ax || ay) {
        const len = Math.hypot(ax, ay);
        const sp = (this.keys.has('ShiftLeft') || this.keys.has('ShiftRight') ? 370 : 220) * dt;
        this.move(p, (ax / len) * sp, (ay / len) * sp, 11);
        p.angle = Math.atan2(ay, ax);
        p.walk += dt * (sp > 5 ? 14 : 9);
        moving = true;
      }
    }
    // breadcrumb trail (for light trails and the cops)
    const lastT = this.trail[this.trail.length - 1];
    if (moving && (!lastT || Math.hypot(lastT.x - p.x, lastT.y - p.y) > 6)) {
      this.trail.push({ x: p.x, y: p.y, t: this.t });
      if (this.trail.length > 700) this.trail.shift();
    }
    this.updatePolice(dt);
    this.updateTraffic(dt);
    this.updateCelebrations(dt);
    // camera
    const lead = p.inCar && this.car ? 60 * Math.abs(this.car.speed) / this.car.max : 0;
    const tx = p.x + Math.cos(p.angle) * lead, ty = p.y + Math.sin(p.angle) * lead;
    this.cam.x += (tx - this.cam.x) * Math.min(1, dt * 6);
    this.cam.y += (ty - this.cam.y) * Math.min(1, dt * 6);
    this.shake *= Math.max(0, 1 - dt * 8);
    // nearest door
    let best = null, bd = 85;
    for (const l of this.world.lots) {
      if (l.kind !== 'job' && l.kind !== 'safehouse' && l.kind !== 'garage') continue;
      const d = Math.hypot(l.door.x - p.x, l.door.y - p.y);
      if (d < bd) { bd = d; best = l; }
    }
    if (best !== this.near) { this.near = best; this.h.setPrompt(best); }
  }

  // ------------------------------------------------------------ case closed!
  celebrate(problemId) {
    if (!this.world.jobs[problemId]) return;
    this.celebrations[problemId] = { t0: this.t, bursts: 0 };
  }
  celebElapsed(id) {
    const c = this.celebrations[id];
    if (!c) return null;
    const e = this.t - c.t0;
    if (e > 7) { delete this.celebrations[id]; return null; }
    return e;
  }
  updateCelebrations(dt) {
    for (const id in this.celebrations) {
      const c = this.celebrations[id], e = this.t - c.t0, l = this.world.jobs[id];
      const want = e < 1.8 ? 0 : Math.min(12, Math.floor((e - 1.8) / 0.3) + 1);
      while (c.bursts < want && l) {
        c.bursts++;
        const R = Math.random;
        const cx = l.b.x + l.b.w * (0.1 + R() * 0.8), cy = l.b.y - 20 + R() * l.b.h * 0.55, col = FIREWORK[Math.floor(R() * FIREWORK.length)], col2 = FIREWORK[Math.floor(R() * FIREWORK.length)];
        const n = 36 + Math.floor(R() * 16);
        for (let k = 0; k < n; k++) {
          const a = (k / n) * Math.PI * 2 + R() * 0.1, sp = 170 + R() * 130;
          this.particles.push({ x: cx, y: cy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 1.0 + R() * 0.7, col: k % 3 ? col : col2 });
        }
        this.particles.push({ x: cx, y: cy, vx: 0, vy: 0, life: 0.18, col: P.white, flash: true });
        this.h.sound(c.bursts % 2 ? 'pop' : 'pop2');
      }
    }
    for (const p of this.particles) { p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 260 * dt; p.vx *= 1 - dt * 1.5; p.life -= dt; }
    this.particles = this.particles.filter(p => p.life > 0);
  }

  updatePolice(dt) {
    const want = Math.max(0, Math.min(4, this.h.heat() - 1));
    const p = this.player;
    while (this.police.length < want) {
      // roll in from down the nearest east-west street, off screen
      const k = this.police.length;
      const row = Math.max(0, Math.min(this.world.rows, Math.round((p.y - ROAD / 2) / CELL)));
      const dir = k % 2 ? 1 : -1;
      const x = Math.max(40, Math.min(this.world.W - 40, p.x + dir * (900 + k * 120)));
      this.police.push({ x, y: roadX(row) + 24 * dir, angle: dir > 0 ? Math.PI : 0, leaving: 0, siren: 0 });
    }
    this.police.forEach((c, i) => {
      if (i >= want) { c.leaving += dt; c.x += Math.cos(c.angle) * 500 * dt; c.y += Math.sin(c.angle) * 500 * dt; return; }
      const keep = 90 + i * 55;  // tail the player, don't sit on them
      let tgt = null;
      for (let k = this.trail.length - 1; k >= 0; k--) {
        const q = this.trail[k];
        if (Math.hypot(q.x - p.x, q.y - p.y) >= keep) { tgt = q; break; }
      }
      const dp = Math.hypot(p.x - c.x, p.y - c.y);
      if (!tgt || dp < keep) {
        if (dp < keep * 0.7 && dp > 1) { c.x -= (p.x - c.x) / dp * 120 * dt; c.y -= (p.y - c.y) / dp * 120 * dt; }
        return;
      }
      const dx = tgt.x - c.x, dy = tgt.y - c.y, d = Math.hypot(dx, dy);
      if (d > 2) {
        const sp = Math.min(d, (240 + d * 2.2) * dt);
        c.x += (dx / d) * sp; c.y += (dy / d) * sp;
        const a = Math.atan2(dy, dx);
        let da = a - c.angle; while (da > Math.PI) da -= TAU; while (da < -Math.PI) da += TAU;
        c.angle += da * Math.min(1, dt * 8);
      }
    });
    this.police = this.police.filter(c => c.leaving < 3);
  }

  updateTraffic(dt) {
    for (const c of this.npcs) {
      const x0 = roadX(c.i), y0 = roadX(c.j), x1 = roadX(c.ti), y1 = roadX(c.tj);
      const len = Math.hypot(x1 - x0, y1 - y0) || 1;
      // slow down if the player is right in front
      const fx = c.x + Math.cos(c.angle) * 50, fy = c.y + Math.sin(c.angle) * 50;
      const blockedByPlayer = Math.hypot(fx - this.player.x, fy - this.player.y) < 40;
      c.p += (blockedByPlayer ? 0 : c.speed * dt) / len;
      if (c.p >= 1) { this.pickNext(c, this.rand); continue; }
      const ang = Math.atan2(y1 - y0, x1 - x0);
      const off = 18;
      c.x = x0 + (x1 - x0) * c.p - Math.sin(ang) * off;
      c.y = y0 + (y1 - y0) * c.p + Math.cos(ang) * off;
      c.angle = ang;
    }
    for (const p of this.peds) {
      p.s = (p.s + p.speed * dt + 4) % 4;
      const l = p.l, inset = SIDE / 2, x0 = l.x + inset, y0 = l.y + inset, w = BLOCK - 2 * inset;
      const side = Math.floor(p.s), f = p.s - side;
      const pts = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + w], [x0, y0 + w], [x0, y0]];
      const [ax, ay] = pts[side], [bx, by] = pts[side + 1];
      p.x = ax + (bx - ax) * f; p.y = ay + (by - ay) * f;
      p.a = Math.atan2(by - ay, bx - ax) + (p.speed < 0 ? Math.PI : 0);
    }
  }

  // ------------------------------------------------------------ render
  frame(now) {
    const dt = Math.min(0.05, (now - this.last) / 1000);
    this.last = now;
    this.update(dt);
    this.render();
    this.renderMinimap();
    requestAnimationFrame((t) => this.frame(t));
  }

  X(wx) { return Math.round(wx * S) - this.ox; }
  Y(wy) { return Math.round(wy * S) - this.oy; }
  rect(wx, wy, ww, wh, col) {
    const x0 = this.X(wx), y0 = this.Y(wy);
    this.b.fillStyle = col; this.b.fillRect(x0, y0, this.X(wx + ww) - x0, this.Y(wy + wh) - y0);
  }
  box(x, y, w, h, col) { this.b.fillStyle = col; this.b.fillRect(x, y, w, h); }
  frameBox(x, y, w, h, col) { const b = this.b; b.fillStyle = col; b.fillRect(x, y, w, 1); b.fillRect(x, y + h - 1, w, 1); b.fillRect(x, y, 1, h); b.fillRect(x + w - 1, y, 1, h); }
  sprite(img, wx, wy) { this.b.drawImage(img, this.X(wx) - (img.width >> 1), this.Y(wy) - (img.height >> 1)); }
  blink(rate = 2, off = 0) { return Math.floor(this.t * rate + off) % 2 === 0; }

  render() {
    const b = this.b, w = this.world, bw = this.buf.width, bh = this.buf.height;
    const sh = Math.round(this.shake);
    this.ox = Math.round(this.cam.x * S) - (bw >> 1) + (sh ? Math.round((Math.random() - 0.5) * sh) : 0);
    this.oy = Math.round(this.cam.y * S) - (bh >> 1) + (sh ? Math.round((Math.random() - 0.5) * sh) : 0);
    const align = new DOMMatrix().translate(-this.ox, -this.oy);
    for (const pat of [this.grass, this.walk, this.lot, this.grime, this.dirt, this.lawn]) pat.setTransform(align);
    const vx0 = this.ox / S - 200, vy0 = this.oy / S - 200, vx1 = (this.ox + bw) / S + 200, vy1 = (this.oy + bh) / S + 200;
    const vis = (x, y, ww, hh) => x + ww > vx0 && x < vx1 && y + hh > vy0 && y < vy1;

    b.fillStyle = P.black; b.fillRect(0, 0, bw, bh);
    this.rect(0, 0, w.W, w.H, P.navy);
    // lane markings (dashes aligned to the world grid so they don't crawl)
    b.fillStyle = P.yellow;
    for (let i = 0; i <= w.cols; i++) {
      const x = this.X(roadX(i)); if (x < -2 || x > bw + 2) continue;
      const y0 = Math.max(this.Y(0), 0), y1 = Math.min(this.Y(w.H), bh);
      for (let y = y0 - ((y0 + this.oy) % 8 + 8) % 8; y < y1; y += 8) b.fillRect(x, y, 1, 4);
    }
    for (let j = 0; j <= w.rows; j++) {
      const y = this.Y(roadX(j)); if (y < -2 || y > bh + 2) continue;
      const x0 = Math.max(this.X(0), 0), x1 = Math.min(this.X(w.W), bw);
      for (let x = x0 - ((x0 + this.oy * 0 + this.ox) % 8 + 8) % 8; x < x1; x += 8) b.fillRect(x, y, 4, 1);
    }
    // blocks
    const visLots = w.lots.filter(l => vis(l.x, l.y, BLOCK, BLOCK));
    for (const l of visLots) {
      const x0 = this.X(l.x), y0 = this.Y(l.y), s = this.X(l.x + BLOCK) - x0, sw = SIDE * S;
      b.fillStyle = this.walk; b.fillRect(x0, y0, s, s);
      this.frameBox(x0, y0, s, s, P.silver);
      // zebra crossings in front of special doors
      if (l.kind !== 'filler' && l.kind !== 'park') for (let k = -6; k <= 6; k += 3) this.box(this.X(l.door.x) + k - 1, y0 + s + 2, 2, 6, P.white);
      if (l.kind === 'park') {
        b.fillStyle = this.grass; b.fillRect(x0 + sw, y0 + sw, s - 2 * sw, s - 2 * sw);
        this.box(x0 + sw, y0 + (s >> 1) - 1, s - 2 * sw, 3, P.tan);
        if (l.pond) { const px = x0 + sw + 10, py = y0 + sw + 8; this.box(px + 2, py, 18, 12, P.cobalt); this.box(px, py + 2, 22, 8, P.cobalt); this.box(px + 3, py + 2, 14, 7, P.blue); this.box(px + 5, py + 3, 3, 1, P.white); }
        for (const t of l.trees) this.sprite(treeSprite(), t.x, t.y);
      } else {
        const look = this.jobLook(l);
        b.fillStyle = look === 'crime' ? this.dirt : look === 'biz' ? this.lawn : this.lot;
        b.fillRect(x0 + sw, y0 + sw, s - 2 * sw, s - 2 * sw);
        if (look === 'biz') {   // flower beds
          const R = rng(l.seed ^ 0xf10);
          for (let k = 0; k < 26; k++) {
            const fx = x0 + sw + 1 + Math.floor(R() * (s - 2 * sw - 3)), fy = y0 + sw + 1 + Math.floor(R() * (s - 2 * sw - 3));
            this.box(fx, fy, 1, 1, [P.pink, P.yellow, P.white, P.red, P.blue][k % 5]);
          }
        }
        if (l.district) this.frameBox(x0 + sw, y0 + sw, s - 2 * sw, s - 2 * sw, look === 'crime' ? P.black : look === 'biz' ? l.district.color : dark(l.district.color));
      }
    }
    // street lamps with dithered light pools
    const pool = lightPool(18, P.lavender, 0.32), warm = lightPool(26, P.yellow, 0.26);
    for (const l of visLots) {
      const look = this.jobLook(l);
      if (look === 'biz') {
        for (const [cx, cy] of [[l.door.x, l.door.y + 24], [l.x + 40, l.y + BLOCK + 8], [l.x + BLOCK - 40, l.y + BLOCK + 8]]) b.drawImage(warm, this.X(cx) - 26, this.Y(cy) - 26);
      }
      if (look === 'crime') continue;
      for (const [cx, cy] of [[l.x + 12, l.y + 12], [l.x + BLOCK - 12, l.y + 12], [l.x + 12, l.y + BLOCK - 12], [l.x + BLOCK - 12, l.y + BLOCK - 12]]) {
        const x = this.X(cx), y = this.Y(cy);
        b.drawImage(pool, x - 18, y - 18);
      }
    }
    for (const l of visLots) {
      for (const [cx, cy] of [[l.x + 12, l.y + 12], [l.x + BLOCK - 12, l.y + 12], [l.x + 12, l.y + BLOCK - 12], [l.x + BLOCK - 12, l.y + BLOCK - 12]]) {
        const x = this.X(cx), y = this.Y(cy);
        this.box(x - 1, y - 1, 3, 3, P.black); this.box(x, y, 1, 1, this.jobLook(l) === 'crime' ? P.slate : P.cream);
      }
    }
    // door mats
    for (const l of visLots) {
      if (l.kind === 'filler' || l.kind === 'park') continue;
      const col = this.lotColor(l), x = this.X(l.door.x), y = this.Y(l.door.y);
      this.box(x - 6, y - 3, 12, 5, P.black);
      this.box(x - 5, y - 2, 10, 3, this.blink(2, l.bx * 0.3) ? col : dark(col));
    }
    // GPS route: marching dots
    const tgt = this.waypoint && w.jobs[this.waypoint];
    if (tgt) {
      const pts = route(w, this.player.x, this.player.y, tgt);
      const phase = Math.floor(this.t * 10) % 6;
      let acc = 0;
      for (let k = 1; k < pts.length; k++) {
        const ax = this.X(pts[k - 1].x), ay = this.Y(pts[k - 1].y), bx2 = this.X(pts[k].x), by2 = this.Y(pts[k].y);
        const len = Math.max(Math.abs(bx2 - ax), Math.abs(by2 - ay));
        for (let s = 0; s < len; s++) {
          if ((acc + s + 6 - phase) % 6 < 2) {
            const x = Math.round(ax + (bx2 - ax) * s / len), y = Math.round(ay + (by2 - ay) * s / len);
            this.box(x - 1, y - 1, 3, 3, P.black); this.box(x - 1, y - 1, 2, 2, P.pink);
          }
        }
        acc += len;
      }
    }
    // buildings
    for (const l of visLots) {
      if (!l.b) continue;
      this.drawBuilding(l, l.b, false);
      if (l.b2) this.drawBuilding(l, l.b2, true);
    }
    // crime scenes around uncracked vaults, open businesses around cracked ones
    for (const l of visLots) {
      if (l.kind !== 'job') continue;
      const st = this.h.status(l.problem.id), e = this.celebElapsed(l.problem.id);
      if (st.state === 'open') drawCrimeScene(this, l);
      else {
        if (e !== null && e < 3.2) drawCrimeScene(this, l, e);
        drawBusiness(this, l, e, st.state === 'rematch');
      }
    }
    // people & vehicles
    for (const p of this.peds) {
      if (!vis(p.x - 20, p.y - 20, 40, 40)) continue;
      this.drawPerson(p.x, p.y, p.a, p.color, Math.floor(this.t * 4 + p.ph * 4) % 2, p.hair);
    }
    for (const c of this.npcs) if (vis(c.x - 40, c.y - 40, 80, 80)) this.sprite(carSprite(c.color, dirIndex(c.angle)), c.x, c.y);
    if (this.car && !this.player.inCar) this.sprite(carSprite(this.car.color, dirIndex(this.car.angle)), this.car.x, this.car.y);
    const trailCol = this.h.trailColor();
    if (trailCol) {
      for (const q of this.trail) {
        const age = this.t - q.t; if (age > 1.2) continue;
        const sz = age < 0.4 ? 3 : age < 0.8 ? 2 : 1;
        this.box(this.X(q.x) - (sz >> 1), this.Y(q.y) - (sz >> 1), sz, sz, age < 0.6 ? trailCol : dark(trailCol));
      }
    }
    for (const c of this.police) this.sprite(copSprite(dirIndex(c.angle), this.blink(8) ? 1 : 0), c.x, c.y);
    const p = this.player;
    if (p.inCar && this.car) this.sprite(carSprite(this.car.color, dirIndex(this.car.angle)), this.car.x, this.car.y);
    else this.drawPerson(p.x, p.y, p.angle, this.h.outfitColor(), Math.floor(p.walk / 2) % 2, P.wine, true);

    // signs, fireworks, banners on top
    for (const l of visLots) if (l.b && l.kind !== 'filler') this.drawSign(l);
    for (const q of this.particles) {
      if (q.flash) { const r = 6; this.box(this.X(q.x) - r, this.Y(q.y) - 1, 2 * r + 1, 3, P.white); this.box(this.X(q.x) - 1, this.Y(q.y) - r, 3, 2 * r + 1, P.white); continue; }
      const sz = q.life > 0.9 ? 3 : q.life > 0.45 ? 2 : 1;
      const x = this.X(q.x), y = this.Y(q.y);
      if (q.life > 0.6) this.box(x - Math.round(q.vx * 0.012), y - Math.round(q.vy * 0.012), 1, 1, dark(q.col));
      this.box(x, y, sz, sz, q.life > 0.3 ? q.col : dark(q.col));
    }
    for (const l of visLots) {
      if (l.kind !== 'job') continue;
      const e = this.celebElapsed(l.problem.id);
      if (e !== null) caseClosed(this, l, e, l._px.x + (l._px.w >> 1), l._px.y);
    }
    if (this.police.length) {
      const on = this.blink(6);
      b.fillStyle = on ? P.red : P.blue; b.fillRect(0, 0, bw >> 1, 2); b.fillRect(0, bh - 2, bw >> 1, 2); b.fillRect(0, 0, 2, bh);
      b.fillStyle = on ? P.blue : P.red; b.fillRect(bw >> 1, 0, bw - (bw >> 1), 2); b.fillRect(bw >> 1, bh - 2, bw - (bw >> 1), 2); b.fillRect(bw - 2, 0, 2, bh);
    }
    this.ctx.imageSmoothingEnabled = false;
    this.ctx.drawImage(this.buf, 0, 0, bw * this.px, bh * this.px);
  }

  drawPerson(wx, wy, a, color, frame, hair, player = false, opts = {}) {
    const c = Math.cos(a), s = Math.sin(a);
    const dir = Math.abs(c) > Math.abs(s) ? (c > 0 ? 'right' : 'left') : (s > 0 ? 'down' : 'up');
    const img = personSprite(dir, frame, color, hair, opts.skin, opts.badge);
    const x = this.X(wx) - (img.width >> 1), y = this.Y(wy) - img.height + 3;
    this.box(x + 1, y + img.height - 1, img.width - 2, 2, P.black);
    if (player) { // outline so you can always spot yourself
      this.b.globalAlpha = 1;
      for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) this.b.drawImage(personSprite(dir, frame, P.black, P.black), x + dx, y + dy);
    }
    this.b.drawImage(img, x, y);
  }

  jobLook(l) {
    if (l.kind !== 'job') return null;
    const st = this.h.status(l.problem.id);
    if (st.state === 'open') return 'crime';
    const e = this.celebElapsed(l.problem.id);
    return e !== null && e < 3.2 ? 'crime' : 'biz';
  }

  lotColor(l) {
    if (l.kind === 'safehouse') return P.lavender;
    if (l.kind === 'garage') return P.orange;
    const st = this.h.status(l.problem.id);
    if (st.state === 'cracked') return STATUS_COLOR.cracked;
    if (st.state === 'rematch') return STATUS_COLOR.rematch;
    if (st.daily) return STATUS_COLOR.daily;
    return DIFF_COLOR[l.problem.difficulty];
  }

  drawBuilding(l, bb, sub) {
    const x = this.X(bb.x), y = this.Y(bb.y), w = this.X(bb.x + bb.w) - x, h = this.Y(bb.y + bb.h) - y;
    const f = l.kind === 'job' ? 13 : Math.max(8, Math.min(h - 12, Math.round(10 + (sub ? l.h * 0.6 : l.h) * 40)));
    const rh = h - f;
    const look = this.jobLook(l);
    let roof = l.roof, roofHi = l.roofHi, wall = l.wall;
    if (look === 'crime') { roof = P.plumgray; roofHi = P.slate; wall = P.ink; }
    else if (look === 'biz') { roof = l.district.color; roofHi = P.white; wall = dark(l.district.color); }
    this.box(x + 3, y + 3, w, h, P.black);           // drop shadow
    this.box(x - 1, y - 1, w + 2, h + 2, P.black);   // outline
    // roof
    this.box(x, y, w, rh, roof);
    if (look === 'crime') {   // grimy, cracked, abandoned
      this.b.fillStyle = this.grime; this.b.fillRect(x, y, w, rh);
      const R0 = rng(l.seed ^ 0xc4ac);
      for (let k = 0; k < 3; k++) {
        let cx = x + 4 + Math.floor(R0() * (w - 8)), cy = y + 3 + Math.floor(R0() * (rh - 8));
        for (let j = 0; j < 7; j++) { this.box(cx, cy, 1, 1, P.black); cx += R0() < 0.5 ? 1 : 0; cy += 1; }
      }
    } else if (look === 'biz') {  // fresh paint: a lighter inner band
      this.box(x + 2, y + 2, w - 4, 1, roofHi); this.box(x + 2, y + 2, 1, rh - 5, roofHi);
    }
    this.box(x, y, w, 1, roofHi); this.box(x, y, 1, rh, roofHi);
    if (l.kind === 'filler') { for (let yy = y + 5; yy < y + rh - 4; yy += 6) this.box(x + 3, yy, w - 6, 1, dark(l.roof)); }
    for (const d of (sub ? [] : l.details)) {
      if (l.kind !== 'filler') continue;
      const px = x + Math.floor(d.u * (w - 10)) + 2, py = y + 3 + Math.floor(d.v * Math.max(1, rh - 12));
      if (d.kind === 'ac') { this.box(px - 1, py - 1, 7, 6, P.black); this.box(px, py, 5, 4, P.silver); this.box(px, py + 3, 5, 1, P.slate); this.box(px + 2, py + 1, 1, 1, P.black); }
      else { this.box(px, py, 3, 3, P.black); this.box(px + 1, py + 1, 1, 1, P.slate); }
    }
    this.box(x, y + rh - 2, w, 1, roofHi);
    this.box(x, y + rh - 1, w, 1, P.black);
    // facade with windows
    const fy = y + rh;
    this.box(x, fy, w, f, wall);
    if (look === 'crime') { this.b.fillStyle = this.grime; this.b.fillRect(x, fy, w, f); }
    const R = rng(l.seed + (sub ? 7 : 0));
    const flick = Math.floor(this.t / 3);
    // jobs: dark & closed while it's a crime scene, lights come on once cracked
    let litP = 0.45, mode = 'normal', e = null;
    if (l.kind === 'job') {
      const st = this.h.status(l.problem.id);
      e = this.celebElapsed(l.problem.id);
      if (st.state === 'open') { mode = 'crime'; litP = 0.06; }
      else { mode = 'biz'; litP = e === null ? 0.85 : Math.max(0.06, Math.min(0.85, (e - 1.5) / 2.5 * 0.85)); }
    }
    let wi = 0;
    for (let wy = fy + 2; wy + 3 <= fy + f - 2; wy += 5) {
      for (let wx = x + 2; wx + 3 <= x + w - 2; wx += 5) {
        const r = R(), lit = r < litP || (mode !== 'biz' && r < litP + 0.05 && (flick + wx) % 3 === 0);
        const c2 = mode === 'biz' ? business(l)[wi++ % 5 ? 'b' : 'neon'] : null;
        this.box(wx, wy, 3, 3, lit ? (mode === 'biz' && wi % 7 === 0 ? c2 : P.yellow) : mode === 'crime' ? P.black : P.midnight);
        if (lit) this.box(wx, wy + 2, 3, 1, P.orange);
        if (mode === 'crime' && !lit && r > 0.7) { this.box(wx - 1, wy + 1, 5, 1, P.brown); }
      }
    }
    if (l.kind === 'job' && !sub) {
      const dx = this.X(l.door.x), dh = Math.min(9, f - 2), top = fy + f - dh;
      this.box(dx - 5, top - 1, 10, dh + 1, P.black);
      if (mode === 'crime') {
        this.box(dx - 4, top, 8, dh, P.midnight);
        drawDoorTape(this, l, dx, top, top + dh - 1);
      } else {
        const z = business(l);
        this.box(dx - 4, top, 8, dh, P.cream);
        this.box(dx - 4, top, 8, 1, z.neon);
        if (Math.floor(this.t * 0.7 + l.bx) % 3 === 0) { this.box(dx - 1, top + 2, 2, 2, P.ink); this.box(dx - 1, top + 4, 2, dh - 4, P.ink); }
      }
    } else if (l.kind !== 'filler' && !sub) {
      const col = this.lotColor(l), dx = this.X(l.door.x), dh = Math.min(9, f - 2);
      this.box(dx - 5, fy + f - dh - 1, 10, dh + 1, P.black);
      this.box(dx - 4, fy + f - dh, 8, dh, dark(col));
      this.box(dx - 4, fy + f - dh, 8, 1, col);
      this.box(dx + 2, fy + f - (dh >> 1), 1, 1, P.yellow);
    } else if (!sub && R() < 0.7) {
      const dx = x + 4 + Math.floor(R() * Math.max(1, w - 12));
      this.box(dx, fy + f - 6, 4, 6, P.black);
    }
    l._px = { x, y, w, h, rh };
  }

  partyLights(l) {
    const { x, y, w, rh } = l._px;
    const cols = [P.red, P.yellow, P.green, P.blue, P.pink, P.orange];
    const tick = Math.floor(this.t * 3);
    let k = 0;
    const bulb = (bx, by) => { const on = (k + tick) % 4 !== 0; this.box(bx, by, 1, 1, on ? cols[k % cols.length] : P.slate); k++; };
    for (let bx = x + 1; bx < x + w - 1; bx += 3) bulb(bx, y - 2 + ((bx - x) % 6 < 3 ? 0 : 1));
    for (let by = y + 2; by < y + rh - 2; by += 3) { bulb(x - 2, by); bulb(x + w + 1, by); }
    // twinkling sparkles above the roof
    const R = rng(l.seed ^ 0x5a7c);
    for (let i = 0; i < 4; i++) {
      const sx = x + 4 + Math.floor(R() * (w - 8)), sy = y - 6 - Math.floor(R() * 10), ph = R() * 6;
      const tw = Math.floor(this.t * 2.2 + ph) % 4;
      if (tw === 0) { this.box(sx, sy, 1, 1, P.white); this.box(sx - 1, sy, 3, 1, P.white); this.box(sx, sy - 1, 1, 3, P.white); }
      else if (tw === 1) this.box(sx, sy, 1, 1, P.yellow);
    }
  }

  drawSign(l) {
    const { x, y, w, rh } = l._px, cx = x + (w >> 1);
    const col = this.lotColor(l);
    if (l.kind === 'safehouse' || l.kind === 'garage') {
      const t1 = l.kind === 'safehouse' ? 'SAFEHOUSE' : 'GARAGE', t2 = l.kind === 'safehouse' ? 'STATS [J]' : 'RIDES [B]';
      drawText(this.b, t1, cx, y + (rh >> 1) - 9, col, { align: 'center' });
      drawText(this.b, t2, cx, y + (rh >> 1) + 2, P.white, { align: 'center' });
      return;
    }
    const pr = l.problem, st = this.h.status(pr.id), e = this.celebElapsed(pr.id);
    const open = st.state === 'open' || (e !== null && e < 3.2);
    const frameCol = open ? col : business(l).neon;
    this.frameBox(x + 2, y + 2, w - 4, rh - 5, frameCol);
    let lines = wrapText(pr.title, w - 10);
    const maxLines = Math.max(1, Math.floor((rh - 19) / 9));
    if (lines.length > maxLines) { lines = lines.slice(0, maxLines); lines[maxLines - 1] = lines[maxLines - 1].replace(/.{0,2}$/, '..'); }
    const top = y + Math.max(5, ((rh - 14 - lines.length * 9) >> 1) + 1);
    const look = this.jobLook(l);
    const bright = look === 'biz' && ['#ffec27', '#f3ef7d', '#a8e72e', '#ffccaa', '#fff1e8', '#ff9d81', '#00e436', '#ffa300'].includes(l.district.color);
    const tcol = look === 'crime' ? P.silver : bright ? P.ink : P.white;
    lines.forEach((ln, i) => drawText(this.b, ln, cx, top + i * 9, tcol, { align: 'center', shadow: bright ? null : P.black }));
    if (look === 'biz') this.partyLights(l);
    if (st.state === 'open') {
      drawText(this.b, st.daily ? 'BOUNTY X2' : pr.difficulty.toUpperCase(), cx, y + rh - 13, st.daily ? P.yellow : DIFF_COLOR[pr.difficulty], { align: 'center' });
    } else neonSign(this, l, cx, y + rh - 13, e, st.state === 'rematch');
    if (st.daily && st.state === 'open') {   // wanted poster for today's double-pay bounty
      const bob = this.blink(2, l.bx * 0.4) ? 0 : 1, py = y - 16 + bob;
      this.box(cx - 13, py, 27, 13, P.black);
      this.frameBox(cx - 13, py, 27, 13, P.yellow);
      drawText(this.b, '$X2', cx + 1, py + 3, P.yellow, { align: 'center', shadow: null });
    }
  }

  // ------------------------------------------------------------ minimap
  mapLayout(W, H) {
    const w = this.world;
    const k = Math.max(3, Math.floor(Math.min((W - 2) / (w.cols + 0.25), (H - 2) / (w.rows + 0.25))));
    const ox = Math.floor((W - k * (w.cols + 0.25)) / 2), oy = Math.floor((H - k * (w.rows + 0.25)) / 2);
    return { k, ox, oy, m: k / CELL };
  }
  drawMap(W, H, labels) {
    const w = this.world;
    const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    const x = cv.getContext('2d');
    const L = this.mapLayout(W, H);
    const mx = (v) => L.ox + Math.round(v * L.m), my = (v) => L.oy + Math.round(v * L.m);
    x.fillStyle = P.black; x.fillRect(0, 0, W, H);
    x.fillStyle = P.navy; x.fillRect(mx(0), my(0), mx(w.W) - mx(0), my(w.H) - my(0));
    for (const l of w.lots) {
      x.fillStyle = l.kind === 'park' ? P.forest : l.kind === 'safehouse' ? P.plum : l.kind === 'garage' ? P.brown
        : l.kind === 'job' ? dark(l.district.color) : l.district && !l.district.hub ? dark(dark(l.district.color)) : P.plumgray;
      x.fillRect(mx(l.x), my(l.y), mx(l.x + BLOCK) - mx(l.x), my(l.y + BLOCK) - my(l.y));
    }
    if (labels) {
      for (const d of w.districts) {
        // one short line on the road above the district, where no building marker can cover it
        const avail = mx(d.rect.x + d.rect.w - ROAD / 2) - mx(d.rect.x + ROAD / 2), maxc = Math.max(3, Math.floor(avail / 6));
        let ln = (MAP_LABEL[d.name] || d.name).toUpperCase();
        if (ln.length > maxc) ln = ln.slice(0, maxc);
        const cx = mx(d.rect.x + d.rect.w / 2), y0 = my(d.rect.y) - 3, tw = ln.length * 6;
        x.fillStyle = P.black; x.fillRect(cx - (tw >> 1) - 2, y0 - 2, tw + 3, 10);
        drawText(x, ln, cx, y0, d.color, { align: 'center', shadow: null });
      }
    }
    cv.L = L;
    return cv;
  }
  drawMarkers(ctx, bg, big) {
    const w = this.world, L = bg.L;
    const mx = (v) => L.ox + Math.round(v * L.m), my = (v) => L.oy + Math.round(v * L.m);
    const r = big ? 3 : 1;
    for (const l of w.lots) {
      if (l.kind === 'filler' || l.kind === 'park') continue;
      const cx = mx(l.x + BLOCK / 2), cy = my(l.y + BLOCK / 2);
      if (l.kind === 'job') {
        ctx.fillStyle = this.jobLook(l) === 'biz' ? l.district.color : P.plumgray;
        ctx.fillRect(mx(l.x), my(l.y), mx(l.x + BLOCK) - mx(l.x), my(l.y + BLOCK) - my(l.y));
      }
      ctx.fillStyle = P.black; ctx.fillRect(cx - r - 1, cy - r - 1, 2 * r + 3, 2 * r + 3);
      ctx.fillStyle = this.lotColor(l); ctx.fillRect(cx - r, cy - r, 2 * r + 1, 2 * r + 1);
    }
    if (this.waypoint && w.jobs[this.waypoint] && this.blink(3)) {
      const l = w.jobs[this.waypoint], x0 = mx(l.x) - 1, y0 = my(l.y) - 1, s = mx(l.x + BLOCK) - mx(l.x) + 2;
      ctx.fillStyle = P.pink; ctx.fillRect(x0, y0, s, 1); ctx.fillRect(x0, y0 + s - 1, s, 1); ctx.fillRect(x0, y0, 1, s); ctx.fillRect(x0 + s - 1, y0, 1, s);
    }
    for (const c of this.police) { ctx.fillStyle = this.blink(8) ? P.red : P.blue; ctx.fillRect(mx(c.x) - 1, my(c.y) - 1, 2, 2); }
    const p = this.player, px = mx(p.x), py = my(p.y), pr = big ? 2 : 1;
    ctx.fillStyle = P.black; ctx.fillRect(px - pr - 1, py - pr - 1, 2 * pr + 3, 2 * pr + 3);
    ctx.fillStyle = this.blink(4) ? P.white : P.yellow; ctx.fillRect(px - pr, py - pr, 2 * pr + 1, 2 * pr + 1);
  }
  renderMinimapBg() { this.mmBg = this.drawMap(this.mm.width, this.mm.height, false); }
  renderMinimap() {
    this.mctx.drawImage(this.mmBg, 0, 0);
    this.drawMarkers(this.mctx, this.mmBg, false);
  }
  renderBigMap(canvas) {
    const r = canvas.getBoundingClientRect();
    canvas.width = Math.max(100, Math.floor(r.width / 2)); canvas.height = Math.max(80, Math.floor(r.height / 2));
    const bg = this.drawMap(canvas.width, canvas.height, true);
    const ctx = canvas.getContext('2d');
    ctx.drawImage(bg, 0, 0);
    this.drawMarkers(ctx, bg, true);
    canvas._map = bg;
  }
  jobAt(canvas, mx, my) {
    const bg = canvas._map; if (!bg) return null;
    const r = canvas.getBoundingClientRect();
    const L = bg.L, ix = mx * canvas.width / r.width, iy = my * canvas.height / r.height;
    const wx = (ix - L.ox) / L.m, wy = (iy - L.oy) / L.m;
    let best = null, bd = 300;
    for (const id in this.world.jobs) {
      const l = this.world.jobs[id];
      const d = Math.hypot(l.x + BLOCK / 2 - wx, l.y + BLOCK / 2 - wy);
      if (d < bd) { bd = d; best = id; }
    }
    return best;
  }
  teleportTo(lot) {
    const x = lot.door.x, y = lot.y + BLOCK + ROAD / 2;
    this.player.x = x; this.player.y = y; this.player.angle = -Math.PI / 2;
    if (this.player.inCar && this.car) { this.car.x = x; this.car.y = y; this.car.angle = -Math.PI / 2; this.car.speed = 0; }
    this.cam.x = x; this.cam.y = y; this.trail = [];
    this.police = [];
  }
  gpsInfo() {
    const l = this.waypoint && this.world.jobs[this.waypoint];
    if (!l) return null;
    const dx = l.door.x - this.player.x, dy = l.door.y - this.player.y;
    return { angle: Math.atan2(dy, dx), dist: Math.hypot(dx, dy), lot: l };
  }
}
