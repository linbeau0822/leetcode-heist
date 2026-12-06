// Crime scenes (unsolved vaults) and open businesses (cracked vaults).
// Every building rolls its own scene from its seed so no two look the same.
import { BLOCK, SIDE } from './world.js';
import { P, makeSprite, rotated, carSprite, copSprite, lightPool, dirIndex, drawText, textWidth, DIRS } from './pixel.js';
import { rng, hashStr } from './world.js';

const LEVEL = { Easy: 0, Medium: 1, Hard: 2 };
const SKINS = [P.peach, P.apricot, P.tan, P.brown, P.rust];
const HAIRS = [P.wine, P.ink, P.brown, P.black, P.cream, P.orange];
const BIZ = [
  { name: 'DINER', neon: P.pink, a: P.red, b: P.white }, { name: 'ARCADE', neon: P.blue, a: P.cobalt, b: P.yellow },
  { name: 'PIZZA', neon: P.orange, a: P.red, b: P.white }, { name: 'NOODLES', neon: P.red, a: P.crimson, b: P.cream },
  { name: 'RECORDS', neon: P.lavender, a: P.plum, b: P.pink }, { name: 'GYM', neon: P.lime, a: P.jade, b: P.white },
  { name: 'COFFEE', neon: P.apricot, a: P.brown, b: P.peach }, { name: 'TACOS', neon: P.yellow, a: P.orange, b: P.green },
  { name: 'BOOKS', neon: P.cream, a: P.teal, b: P.white }, { name: 'CLUB', neon: P.pink, a: P.wine, b: P.lavender },
  { name: 'BANK', neon: P.green, a: P.forest, b: P.silver }, { name: 'BURGERS', neon: P.tangerine, a: P.red, b: P.yellow },
  { name: 'SUSHI', neon: P.salmon, a: P.ink, b: P.white }, { name: 'KARAOKE', neon: P.lime, a: P.plum, b: P.yellow },
];

const SPR = {};
function spr(name) {
  if (SPR[name]) return SPR[name];
  const defs = {
    cone: [['.O.', '.W.', 'OOO'], { O: P.orange, W: P.white }],
    barricade: [['WOWOWOWOW', 'K.......K', 'K.......K'], { W: P.white, O: P.orange, K: P.slate }],
    marker: [['.Y.', 'YKY', 'YYY'], { Y: P.yellow, K: P.black }],
    flood: [['SWWS', '.KK.', '.KK.', 'K..K'], { S: P.silver, W: P.white, K: P.slate }],
    dog: [['....BB', 'BBBBBK', 'BBBBB.', 'B..B..'], { B: P.brown, K: P.black }],
    heli: [['.....KKK.....', '....KBBBK....', 'KKKKBBGGBK...', '....KBBBK....', '.....KKK.....'], { K: P.black, B: P.white, G: P.blue }],
    van: [['KKKKKKKKKKKKKKKKKK', 'KRBBBBBBBBBBBAGGYK', 'KBBBBBBBBBBBBAGGBK', 'KBWWWWWWWWWBBKGGBK', 'KBBBBBBBBBBBBUGGBK', 'KRBBBBBBBBBBBUGGYK', 'KKKKKKKKKKKKKKKKKK'],
      { K: P.black, B: P.slate, W: P.white, G: P.navy, Y: P.yellow, R: P.red, A: P.red, U: P.blue }],
    vanB: [['KKKKKKKKKKKKKKKKKK', 'KRBBBBBBBBBBBAGGYK', 'KBBBBBBBBBBBBAGGBK', 'KBWWWWWWWWWBBKGGBK', 'KBBBBBBBBBBBBUGGBK', 'KRBBBBBBBBBBBUGGYK', 'KKKKKKKKKKKKKKKKKK'],
      { K: P.black, B: P.slate, W: P.white, G: P.navy, Y: P.yellow, R: P.red, A: P.blue, U: P.red }],
  };
  SPR[name] = makeSprite(...defs[name]);
  return SPR[name];
}
const rotCache = new Map();
function rot(name, dir) {
  const k = name + dir;
  if (!rotCache.has(k)) rotCache.set(k, rotated(spr(name), dir * Math.PI * 2 / DIRS));
  return rotCache.get(k);
}

// ------------------------------------------------------------------ scene generation
function frontSlots(l) {
  const y = l.y + BLOCK + 18, dx = l.door.x;
  return [
    { x: dx - 112, y, a: 0 }, { x: dx + 112, y, a: Math.PI }, { x: dx - 170, y, a: Math.PI }, { x: dx + 168, y, a: 0 },
    { x: l.x - 18, y: l.y + BLOCK * 0.55, a: -Math.PI / 2 }, { x: l.x + BLOCK + 18, y: l.y + BLOCK * 0.45, a: Math.PI / 2 },
  ];
}

export function crimeScene(l) {
  if (l.scene) return l.scene;
  const R = rng(l.seed ^ 0x5eed), lv = LEVEL[l.problem.difficulty] ?? 1, b = l.b;
  const x0 = l.x, y0 = l.y, B = BLOCK, front = y0 + B - 6;
  const sc = { tapes: [], posts: [], cars: [], cops: [], props: [], heli: null, lv };
  sc.tapeCols = R() < 0.15 ? [P.red, P.white] : [P.yellow, P.black];
  const style = Math.floor(R() * 5);
  const e = 12, bx0 = b.x - e, by0 = b.y - e, bx1 = b.x + b.w + e, by1 = b.y + b.h + e;
  const line = (pts, sag = 1, loose = false) => sc.tapes.push({ pts, sag, loose, seed: Math.floor(R() * 97) });
  if (style === 0) {          // full perimeter around the building
    line([[bx0, by0], [bx1, by0], [bx1, by1], [bx0, by1], [bx0, by0]], 1);
    sc.posts.push([bx0, by0], [bx1, by0], [bx1, by1], [bx0, by1], [(bx0 + bx1) / 2, by1]);
  } else if (style === 1) {   // long sagging line along the front sidewalk with returns
    const xs = [x0 + 10, x0 + 106, x0 + 202, x0 + 298, x0 + B - 10];
    for (let i = 1; i < xs.length; i++) line([[xs[i - 1], front], [xs[i], front]], 2 + Math.floor(R() * 2));
    line([[x0 + 10, front], [bx0, by1 - 30]], 1); line([[x0 + B - 10, front], [bx1, by1 - 30]], 1);
    xs.forEach(x => sc.posts.push([x, front]));
  } else if (style === 2) {   // zigzag between posts
    const n = 7, pts = [];
    for (let i = 0; i < n; i++) pts.push([x0 + 22 + i * (B - 44) / (n - 1), i % 2 ? front - 20 : front]);
    line(pts, 1);
    pts.forEach(p => sc.posts.push(p));
  } else if (style === 3) {   // L-shaped wrap with one loose end flapping
    const endX = x0 + B * (0.55 + R() * 0.2);
    line([[bx0, by0], [bx0, front - 2], [endX, front - 2]], 1);
    line([[endX, front - 2], [endX + 18, front + 10]], 0, true);
    sc.posts.push([bx0, by0], [bx0, front - 2], [endX, front - 2]);
  } else {                    // double line + barricades
    line([[x0 + 24, front], [x0 + B - 24, front]], 2);
    line([[x0 + 40, front - 18], [x0 + B - 40, front - 18]], 1);
    sc.posts.push([x0 + 24, front], [x0 + B - 24, front], [x0 + 40, front - 18], [x0 + B - 40, front - 18]);
    sc.props.push({ k: 'barricade', x: x0 + 14, y: front + 14 }, { k: 'barricade', x: x0 + B - 14, y: front + 14 });
  }
  // cruisers
  const slots = frontSlots(l).sort(() => R() - 0.5);
  const nCars = [1, 1 + (R() < 0.6), 2 + (R() < 0.5)][lv];
  for (let i = 0; i < nCars; i++) {
    const s = slots.pop(), r = R();
    const tilt = 0;
    sc.cars.push({ x: s.x, y: s.y, a: s.a + tilt, lights: r < 0.5 ? 'flash' : r < 0.75 ? 'slow' : r < 0.9 ? 'off' : 'unmarked', ph: R() * 4 });
  }
  if (lv === 2) {
    if (R() < 0.55) sc.heli = { r: 26 + R() * 14, speed: 0.4 + R() * 0.3, ph: R() * 6 };
    else { const s = slots.pop(); sc.cars.push({ x: s.x, y: s.y, a: Math.abs(Math.sin(s.a)) > 0.5 ? s.a : 0, lights: 'van', ph: R() * 4 }); }
  }
  // officers
  const nCops = [1 + (R() < 0.5), 2 + (R() < 0.6), 3 + Math.floor(R() * 3)][lv];
  const avoid = (x) => Math.abs(x - l.door.x) < 30 ? x + 60 : x;
  for (let i = 0; i < nCops; i++) {
    const r = R(), car = sc.cars[i % sc.cars.length];
    let x, y, face;
    if (r < 0.5) { x = avoid(x0 + 40 + R() * (B - 80)); y = front + 6 + R() * 6; face = R() < 0.6 ? 'down' : 'up'; }
    else if (r < 0.8 && car) { x = car.x + (R() < 0.5 ? -34 : 34); y = car.y - 4; face = x < car.x ? 'right' : 'left'; }
    else { x = R() < 0.5 ? x0 + 12 : x0 + B - 12; y = y0 + B - 12 - R() * 140; face = 'down'; }
    const vest = R() < 0.2;
    sc.cops.push({ x, y, face, mode: R() < 0.3 ? 'patrol' : R() < 0.5 ? 'notes' : 'stand', range: 30 + R() * 50, speed: 18 + R() * 16,
      outfit: vest ? P.lime : [P.blue, P.cobalt, P.cobalt, P.navy][Math.floor(R() * 4)], cap: R() < 0.8 ? P.midnight : HAIRS[Math.floor(R() * HAIRS.length)],
      skin: SKINS[Math.floor(R() * SKINS.length)], badge: !vest, ph: R() * 10, dog: lv > 0 && R() < 0.15 });
  }
  if (lv > 0 && R() < 0.55) {  // detective with flashlight inside the tape
    sc.cops.push({ x: l.door.x + (R() < 0.5 ? -44 : 44), y: b.y + b.h + 10, face: 'up', mode: 'flashlight', outfit: P.tan,
      cap: HAIRS[Math.floor(R() * HAIRS.length)], skin: SKINS[Math.floor(R() * SKINS.length)], ph: R() * 10 });
  }
  // props
  for (let i = 0, n = Math.floor(R() * 4); i < n; i++) {
    let x = l.door.x - 150 + R() * 300; if (Math.abs(x - l.door.x) < 36) x += 72;
    sc.props.push({ k: 'cone', x, y: y0 + B + 6 + R() * 4 });
  }
  if (lv > 0) for (let i = 0, n = 1 + Math.floor(R() * 4); i < n; i++) sc.props.push({ k: 'marker', x: b.x + 8 + R() * (b.w - 16), y: b.y + b.h + 6, n: i + 1 });
  if (lv > 0 && R() < 0.4) sc.props.push({ k: 'flood', x: R() < 0.5 ? x0 + 46 : x0 + B - 46, y: front - 8 });
  if (R() < 0.3) sc.props.push({ k: 'barricade', x: R() < 0.5 ? x0 + 20 : x0 + B - 20, y: y0 + B - 16 });
  l.scene = sc;
  return sc;
}

export function business(l) {
  if (l.biz) return l.biz;
  const R = rng(hashStr(l.problem.id) ^ 0xb12);
  const t = BIZ[((l.problem.order ?? hashStr(l.problem.id)) * 5 + 3) % BIZ.length];
  const crowd = Array.from({ length: 1 + Math.floor(R() * 3) }, () => ({
    dx: (R() < 0.5 ? -1 : 1) * (22 + R() * 40), dy: 4 + R() * 8, outfit: [P.red, P.blue, P.green, P.pink, P.orange, P.white, P.lavender][Math.floor(R() * 7)],
    hair: HAIRS[Math.floor(R() * HAIRS.length)], skin: SKINS[Math.floor(R() * SKINS.length)], ph: R() * 6 }));
  const walker = { side: R() < 0.5 ? -1 : 1, period: 5 + R() * 4, ph: R() * 9, outfit: [P.yellow, P.tangerine, P.blue, P.pink][Math.floor(R() * 4)],
    hair: HAIRS[Math.floor(R() * HAIRS.length)], skin: SKINS[Math.floor(R() * SKINS.length)] };
  const slot = frontSlots(l)[Math.floor(R() * 4)];
  l.biz = { ...t, crowd, walker, car: R() < 0.45 ? { ...slot, color: [P.red, P.silver, P.blue, P.white, P.orange][Math.floor(R() * 5)] } : null,
    planters: R() < 0.7, slot: frontSlots(l)[0] };
  return l.biz;
}

// ------------------------------------------------------------------ drawing helpers
function tape(g, x0, y0, x1, y1, cols, seed, sag = 0, loose = false, thin = false) {
  const dx = x1 - x0, dy = y1 - y0, n = Math.max(Math.abs(dx), Math.abs(dy), 1), horiz = Math.abs(dx) >= Math.abs(dy);
  for (let s = 0; s <= n; s++) {
    const f = s / n;
    let x = Math.round(x0 + dx * f), y = Math.round(y0 + dy * f);
    const wave = (n > 14 || loose) ? Math.round(Math.sin(s * 0.45 + g.t * (loose ? 9 : 4) + seed) * (loose ? 1.3 : 0.6) * (loose ? f : 4 * f * (1 - f))) : 0;
    if (horiz) y += Math.round(sag * 4 * f * (1 - f)) + wave; else x += wave;
    const c = ((s + seed) % 4) < 3 ? cols[0] : cols[1];
    if (thin) g.box(x, y, 1, 1, c);
    else if (horiz) g.box(x, y, 1, 2, c); else g.box(x, y, 2, 1, c);
  }
}
function post(g, x, y) { g.box(x, y - 3, 1, 4, P.slate); g.box(x, y - 3, 1, 1, P.silver); g.box(x + 1, y, 1, 1, P.black); }

function person(g, wx, wy, face, o, frame) {
  const ang = { right: 0, down: Math.PI / 2, left: Math.PI, up: -Math.PI / 2 }[face] ?? Math.PI / 2;
  g.drawPerson(wx, wy, ang, o.outfit, frame, o.cap || o.hair, false, { skin: o.skin, badge: o.badge });
}

// e = seconds since this vault was cracked (null = still an active crime scene)
export function drawCrimeScene(g, l, e = null) {
  const sc = crimeScene(l);
  const gone = (start, end) => e !== null && (e > end || (e > start && Math.floor(e * 12) % 2 === 0));
  // light from flashing cruisers & floodlights (under everything)
  for (const c of sc.cars) {
    if (c.lights !== 'flash' && c.lights !== 'slow' && c.lights !== 'van') continue;
    if (gone(2.4, 3)) continue;
    const on = Math.floor(g.t * (c.lights === 'slow' ? 2 : 6) + c.ph) % 2 === 0;
    const pool = lightPool(16, on ? P.red : P.blue, 0.33);
    g.b.drawImage(pool, g.X(c.x) - 16, g.Y(c.y) - 16);
  }
  for (const p of sc.props) if (p.k === 'flood' && !gone(1.5, 2)) {
    const pool = lightPool(14, P.white, 0.5);
    g.b.drawImage(pool, g.X(l.door.x) - 14 + (p.x < l.door.x ? -12 : 12), g.Y(l.b.y + l.b.h) - 20);
  }
  if (!gone(0.8, 1.3)) {
    for (const t of sc.tapes) for (let i = 1; i < t.pts.length; i++) {
      const [ax, ay] = t.pts[i - 1], [bx, by] = t.pts[i];
      tape(g, g.X(ax), g.Y(ay), g.X(bx), g.Y(by), sc.tapeCols, t.seed + i * 7, t.sag, t.loose);
    }
    for (const [px, py] of sc.posts) post(g, g.X(px), g.Y(py));
  }
  for (const p of sc.props) {
    if (gone(1.8, 2.4)) break;
    if (p.k === 'flood') { g.sprite(spr('flood'), p.x, p.y); continue; }
    g.sprite(spr(p.k), p.x, p.y);
  }
  // cops on foot
  sc.cops.forEach((c, i) => {
    if (e !== null && e > 2.6) return;
    let x = c.x, y = c.y, face = c.face, frame = 0;
    if (e !== null && e > 0.5) {         // packing up: walk off toward the street
      const k = e - 0.5; y += k * 60; face = 'down'; frame = Math.floor(g.t * 6) % 2;
      if (k > 1.6 && Math.floor(g.t * 12) % 2) return;
    } else if (c.mode === 'patrol') {
      const s = Math.sin(g.t * c.speed / c.range + c.ph);
      x += s * c.range; face = Math.cos(g.t * c.speed / c.range + c.ph) > 0 ? 'right' : 'left'; frame = Math.floor(g.t * 5) % 2;
    } else if (c.mode === 'notes' || c.mode === 'flashlight') {
      frame = Math.floor(g.t * 0.8 + c.ph) % 2 && 0;
    } else if (Math.floor(g.t * 0.5 + c.ph) % 5 === 0) {
      face = face === 'down' ? 'left' : face;   // glance around now and then
    }
    person(g, x, y, face, c, frame);
    const px = g.X(x), py = g.Y(y);
    if (c.mode === 'notes' && e === null) { g.box(px + 2, py - 5, 2, 2, P.white); if (Math.floor(g.t * 3 + i) % 2) g.box(px + 2, py - 5, 1, 1, P.slate); }
    if (c.mode === 'flashlight' && e === null) {
      const pool = lightPool(8, P.cream, 0.55);
      g.b.drawImage(pool, px - 8 + Math.round(Math.sin(g.t * 1.3 + c.ph) * 4), py - 22);
    }
    if (c.dog && e === null) g.b.drawImage(spr('dog'), px + 4, py - 3);
  });
  // vehicles (drive off when the case closes)
  for (const c of sc.cars) {
    let x = c.x, y = c.y;
    if (e !== null && e > 1.4) {
      const d = 0.5 * 700 * (e - 1.4) ** 2;
      x += Math.cos(c.a) * d; y += Math.sin(c.a) * d;
    }
    const dir = dirIndex(c.a);
    if (c.lights === 'van') { g.sprite(rot(Math.floor(g.t * 6 + c.ph) % 2 ? 'van' : 'vanB', dir), x, y); continue; }
    if (c.lights === 'unmarked') {
      g.sprite(carSprite(P.ink, dir), x, y);
      if (Math.floor(g.t * 4 + c.ph) % 2) g.box(g.X(x), g.Y(y) - 1, 1, 1, P.red);
      continue;
    }
    const frame = c.lights === 'off' ? 0 : Math.floor(g.t * (c.lights === 'slow' ? 2 : 8) + c.ph) % 2;
    g.sprite(copSprite(dir, c.lights === 'off' ? 2 : frame), x, y);
  }
  // helicopter with a sweeping searchlight
  if (sc.heli && !(e !== null && e > 3)) {
    const h = sc.heli, cx = g.X(l.b.x + l.b.w / 2), cy = g.Y(l.b.y + l.b.h / 2);
    const ang = g.t * h.speed + h.ph;
    const lx = cx + Math.round(Math.cos(ang) * h.r), ly = cy + Math.round(Math.sin(ang) * h.r * 0.7);
    const rise = e !== null ? Math.round((e * 40) ** 1.2) : 0;
    if (e === null || e < 1) g.b.drawImage(lightPool(13, P.white, 0.6), lx - 13, ly - 13);
    const hx = lx - 18, hy = ly - 26 - rise;
    g.box(hx + 6, hy + 30 + rise * 0.3, 7, 3, P.black);
    g.b.drawImage(spr('heli'), hx, hy);
    const fr = Math.floor(g.t * 16) % 2;
    if (fr) { g.box(hx, hy + 2, 13, 1, P.silver); g.box(hx + 6, hy - 3, 1, 11, P.silver); }
    else for (let k = -5; k <= 5; k++) { g.box(hx + 6 + k, hy + 2 + k, 1, 1, P.silver); g.box(hx + 6 + k, hy + 2 - k, 1, 1, P.silver); }
  }
}

export function drawDoorTape(g, l, dx, top, bottom) {
  const cols = crimeScene(l).tapeCols;
  tape(g, dx - 5, top, dx + 4, bottom, cols, 3, 0, false, true);
  tape(g, dx + 4, top, dx - 5, bottom, cols, 5, 0, false, true);
}

// The storefront: awning, lit door, planters, customers. e = seconds since cracked (for the reveal).
export function drawBusiness(g, l, e = null, rematch = false) {
  const z = business(l);
  const show = e === null || e > 3;
  const { x, w } = l._px, fy = l._px.y + l._px.rh, f = l._px.h - l._px.rh;
  const dx = g.X(l.door.x), dh = Math.min(9, f - 2), top = fy + f - dh;
  if (show) {
    // striped awning over the door
    for (let i = 0; i < 16; i++) g.box(dx - 8 + i, top - 4, 1, 3, Math.floor(i / 2) % 2 ? z.a : z.b);
    for (let i = 0; i < 16; i += 2) g.box(dx - 8 + i, top - 1, 1, 1, z.a);
    if (z.planters) for (const s of [-1, 1]) {
      const px = dx + s * 12 - 1, py = g.Y(l.door.y) - 2;
      g.box(px, py, 3, 2, P.brown); g.box(px, py - 1, 1, 1, P.green); g.box(px + 2, py - 1, 1, 1, P.green); g.box(px + 1, py - 2, 1, 1, z.neon);
    }
    if (z.car) g.sprite(carSprite(z.car.color, dirIndex(z.car.a)), z.car.x, z.car.y);
    for (const c of z.crowd) {
      const fr = Math.floor(g.t * 1.5 + c.ph) % 2;
      g.drawPerson(l.door.x + c.dx, l.door.y + c.dy, c.dx < 0 ? 0 : Math.PI, c.outfit, fr, c.hair, false, { skin: c.skin });
    }
    // one customer strolls in and out of the door
    const wk = z.walker, ph = ((g.t + wk.ph) % wk.period) / wk.period;
    if (ph < 0.8) {
      const k = ph < 0.4 ? ph / 0.4 : 1 - (ph - 0.4) / 0.4;
      const wx = l.door.x + wk.side * 90 * (1 - k), wy = l.door.y + 8 - k * 8;
      g.drawPerson(wx, wy, ph < 0.4 ? (wk.side < 0 ? 0 : Math.PI) : (wk.side < 0 ? Math.PI : 0), wk.outfit, Math.floor(g.t * 6) % 2, wk.hair, false, { skin: wk.skin });
    }
  }
  if (rematch) {  // a detective is back sniffing around
    const s = frontSlots(l)[1];
    g.sprite(carSprite(P.ink, dirIndex(s.a)), s.x, s.y);
    if (Math.floor(g.t * 4) % 2) g.box(g.X(s.x), g.Y(s.y) - 1, 1, 1, P.red);
    g.drawPerson(l.door.x + 30, l.door.y + 4, -Math.PI / 2, P.tan, 0, P.ink, false, { skin: P.apricot });
    const px = g.X(l.door.x + 30), py = g.Y(l.door.y + 4);
    if (Math.floor(g.t * 2) % 2) drawText(g.b, '?', px, py - 20, P.pink, { align: 'center' });
  }
}

export function neonSign(g, l, cx, y, e = null, rematch = false) {
  const z = business(l);
  if (e !== null && e < 3.2) return;
  const warm = e !== null && e < 4.2;
  const text = rematch && Math.floor(g.t / 1.5) % 2 ? 'REMATCH?' : z.name;
  const col = rematch && text === 'REMATCH?' ? P.pink : z.neon;
  const w = textWidth(text);
  let x = Math.round(cx - w / 2);
  const tick = Math.floor(g.t * 10);
  for (let i = 0; i < text.length; i++) {
    const h = hashStr(l.problem.id + i + ':' + Math.floor(tick / 3));
    const off = warm ? (h % 3 === 0) : (h % 53 === 0);
    drawText(g.b, text[i], x, y, off ? P.slate : col, { shadow: off ? null : P.black });
    x += 6;
  }
  if (!warm && Math.floor(g.t * 2) % 2) { g.box(Math.round(cx - w / 2) - 4, y + 3, 2, 2, col); g.box(Math.round(cx + w / 2) + 3, y + 3, 2, 2, col); }
}

export function caseClosed(g, l, e, cx, topY) {
  if (e < 0.2 || e > 5.5) return;
  const rise = Math.min(10, Math.round(e * 4));
  const col = Math.floor(g.t * 6) % 2 ? P.yellow : P.white;
  const y = topY - 22 - rise;
  const w = textWidth('CASE CLOSED', 2);
  g.box(Math.round(cx - w / 2) - 4, y - 4, w + 10, 22, P.black);
  g.frameBox(Math.round(cx - w / 2) - 4, y - 4, w + 10, 22, col);
  drawText(g.b, 'CASE CLOSED', cx, y, col, { scale: 2, align: 'center', shadow: P.red });
}
