// City generation: every topic becomes a district, every problem a building with a vault.
// All sizes are multiples of 4 world units = 1 screen "pixel" at the game's pixel scale.
import { P, dark } from './pixel.js';

export const BLOCK = 384, ROAD = 128, SIDE = 32, CELL = BLOCK + ROAD;
export const DIFF_COLOR = { Easy: P.green, Medium: P.orange, Hard: P.red };
export const STATUS_COLOR = { cracked: P.silver, rematch: P.pink, daily: P.yellow };
const DISTRICT_COLORS = [P.blue, P.pink, P.green, P.orange, P.lavender, P.red, P.yellow, P.tangerine, P.lime, P.apricot, P.salmon, P.cream,
  P.jade, P.peach, P.crimson, P.silver];
const FILLER_ROOFS = [[P.slate, P.silver], [P.plumgray, P.slate], [P.rust, P.brown], [P.teal, P.cobalt], [P.wine, P.mauve], [P.tan, P.peach]];

export function hashStr(s) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const q4 = (v) => Math.round(v / 4) * 4;

export function roadX(i) { return ROAD / 2 + i * CELL; }
export function cellRect(bx, by) { return { x: ROAD + bx * CELL, y: ROAD + by * CELL, w: BLOCK, h: BLOCK }; }

export function buildWorld(problems) {
  const topics = [];
  for (const p of problems) if (!topics.includes(p.topic)) topics.push(p.topic);
  const districts = [{ name: 'Downtown', hub: true, color: P.white, items: ['safehouse', 'garage'] }];
  topics.forEach((t, i) => districts.push({
    name: t, color: DISTRICT_COLORS[i % DISTRICT_COLORS.length],
    items: problems.filter(p => p.topic === t).sort((a, b) => a.order - b.order),
  }));
  for (const d of districts) {
    const slots = Math.ceil(d.items.length * 1.4) + (d.hub ? 2 : 1);
    d.w = Math.max(3, Math.ceil(Math.sqrt(slots)));   // 3+ blocks wide so the map label fits
    d.h = Math.max(2, Math.ceil(slots / d.w));
  }
  const area = districts.reduce((s, d) => s + d.w * d.h, 0);
  const maxW = Math.max(6, Math.ceil(Math.sqrt(area) * 1.25));
  let cx = 0, cy = 0, rowH = 0;
  for (const d of districts) {
    if (cx + d.w > maxW && cx > 0) { cy += rowH; cx = 0; rowH = 0; }
    d.bx = cx; d.by = cy; cx += d.w; rowH = Math.max(rowH, d.h);
  }
  const cols = Math.max(...districts.map(d => d.bx + d.w));
  const rows = cy + rowH;
  const cells = Array.from({ length: rows }, () => Array(cols).fill(null));
  const jobs = {};
  const lots = [];

  const makeLot = (bx, by, district, kind, extra = {}) => {
    const r = cellRect(bx, by);
    const rand = rng(hashStr(`${bx},${by},${kind}`));
    const lot = { bx, by, ...r, district, kind, ...extra, seed: Math.floor(rand() * 1e9) };
    lot.door = { x: r.x + BLOCK / 2, y: r.y + BLOCK - SIDE / 2 };
    if (kind === 'park') {
      lot.trees = Array.from({ length: 6 + Math.floor(rand() * 6) }, () => ({
        x: q4(r.x + SIDE + 40 + rand() * (BLOCK - 2 * SIDE - 80)), y: q4(r.y + SIDE + 40 + rand() * (BLOCK - 2 * SIDE - 80)) }));
      lot.pond = rand() < 0.35;
    } else {
      const special = kind !== 'filler';
      const mx = special ? 24 : q4(8 + rand() * 40), mt = special ? 24 : q4(8 + rand() * 40);
      lot.b = { x: r.x + SIDE + mx, y: r.y + SIDE + mt, w: BLOCK - 2 * SIDE - 2 * mx, h: BLOCK - 2 * SIDE - mt - 16 };
      if (kind === 'filler' && rand() < 0.35) {  // some fillers are two buildings
        const split = q4(lot.b.w * (0.4 + rand() * 0.2));
        lot.b2 = { x: lot.b.x + split + 16, y: lot.b.y + q4(rand() * 40), w: lot.b.w - split - 16, h: 0 };
        lot.b2.h = lot.b.y + lot.b.h - lot.b2.y;
        lot.b.w = split - 16;
      }
      lot.h = kind === 'job' ? ({ Easy: 0.12, Medium: 0.2, Hard: 0.3 }[extra.problem?.difficulty] || 0.2) : 0.06 + rand() * 0.22;
      if (kind === 'job') { lot.roof = dark(district.color); lot.roofHi = district.color; lot.wall = dark(lot.roof); }
      else if (kind === 'safehouse') { lot.roof = P.plum; lot.roofHi = P.lavender; lot.wall = P.wine; }
      else if (kind === 'garage') { lot.roof = P.brown; lot.roofHi = P.orange; lot.wall = P.rust; }
      else {
        const pair = district && rand() < 0.35 ? [dark(dark(district.color)), dark(district.color)] : FILLER_ROOFS[Math.floor(rand() * FILLER_ROOFS.length)];
        lot.roof = pair[0]; lot.roofHi = pair[1]; lot.wall = dark(pair[0]) === pair[0] ? P.ink : dark(pair[0]);
      }
      lot.details = Array.from({ length: Math.floor(rand() * 4) }, () => ({ u: rand() * 0.7 + 0.1, v: rand() * 0.6 + 0.1, kind: rand() < 0.5 ? 'ac' : 'vent' }));
    }
    lots.push(lot);
    cells[by][bx] = lot;
    return lot;
  };

  for (const d of districts) {
    const slots = [];
    for (let y = 0; y < d.h; y++) for (let x = 0; x < d.w; x++) slots.push([d.bx + x, d.by + y]);
    const rand = rng(hashStr(d.name));
    for (let i = slots.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [slots[i], slots[j]] = [slots[j], slots[i]]; }
    if (d.hub) {
      slots.sort((a, b) => (a[1] - b[1]) || (a[0] - b[0]));
      makeLot(...slots[0], d, 'safehouse');
      makeLot(...slots[1], d, 'garage');
      slots.slice(2).forEach(([x, y], i) => makeLot(x, y, d, i % 2 ? 'park' : 'filler'));
      continue;
    }
    const jobSlots = slots.slice(0, d.items.length).sort((a, b) => (a[1] - b[1]) || (a[0] - b[0]));
    d.items.forEach((p, i) => { jobs[p.id] = makeLot(...jobSlots[i], d, 'job', { problem: p }); });
    slots.slice(d.items.length).forEach(([x, y]) => makeLot(x, y, d, rand() < 0.4 ? 'park' : 'filler'));
  }
  for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) if (!cells[y][x]) makeLot(x, y, null, 'filler');

  const W = ROAD + cols * CELL, H = ROAD + rows * CELL;
  const safehouse = lots.find(l => l.kind === 'safehouse');
  const garage = lots.find(l => l.kind === 'garage');
  for (const d of districts) d.rect = { x: ROAD + d.bx * CELL - ROAD / 2, y: ROAD + d.by * CELL - ROAD / 2, w: d.w * CELL, h: d.h * CELL };
  return {
    W, H, cols, rows, cells, lots, jobs, districts, safehouse, garage,
    spawn: { x: safehouse.door.x, y: safehouse.y + BLOCK + ROAD / 2 },
  };
}

// Solid rectangles near a point (for collisions)
export function solidsNear(world, x, y) {
  const bx = Math.floor((x - ROAD) / CELL), by = Math.floor((y - ROAD) / CELL);
  const out = [];
  for (let j = by - 1; j <= by + 1; j++) for (let i = bx - 1; i <= bx + 1; i++) {
    const l = world.cells[j]?.[i];
    if (!l || !l.b) continue;
    out.push(l.b);
    if (l.b2) out.push(l.b2);
  }
  return out;
}

// Route along the road grid from (x,y) to a lot's door: a list of points.
export function route(world, x, y, lot) {
  const clampI = (v, max) => Math.max(0, Math.min(max, v));
  const iy = clampI(Math.round((y - ROAD / 2) / CELL), world.rows);
  const ix = clampI(Math.round((x - ROAD / 2) / CELL), world.cols);
  const iyT = lot.by + 1, YT = roadX(iyT);
  const dRow = Math.abs(y - roadX(iy)), dCol = Math.abs(x - roadX(ix));
  let pts;
  if (dRow <= dCol) {
    const Y = roadX(iy);
    const ixT = Math.abs(roadX(lot.bx) - x) <= Math.abs(roadX(lot.bx + 1) - x) ? lot.bx : lot.bx + 1;
    pts = iy === iyT ? [{ x, y }, { x, y: Y }, { x: lot.door.x, y: Y }]
      : [{ x, y }, { x, y: Y }, { x: roadX(ixT), y: Y }, { x: roadX(ixT), y: YT }, { x: lot.door.x, y: YT }];
  } else {
    const X = roadX(ix);
    pts = [{ x, y }, { x: X, y }, { x: X, y: YT }, { x: lot.door.x, y: YT }];
  }
  pts.push({ x: lot.door.x, y: lot.door.y });
  return pts.filter((p, i) => i === 0 || Math.hypot(p.x - pts[i - 1].x, p.y - pts[i - 1].y) > 1);
}
