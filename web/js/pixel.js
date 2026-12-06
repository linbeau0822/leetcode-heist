// 8-bit toolkit: palette, a 5x7 bitmap font for in-world text, sprites and pixel icons.

// PICO-8 palette (16) + its extended "secret" palette (16).
export const P = {
  black: '#000000', navy: '#1d2b53', plum: '#7e2553', forest: '#008751', brown: '#ab5236', slate: '#5f574f',
  silver: '#c2c3c7', white: '#fff1e8', red: '#ff004d', orange: '#ffa300', yellow: '#ffec27', green: '#00e436',
  blue: '#29adff', lavender: '#83769c', pink: '#ff77a8', peach: '#ffccaa',
  ink: '#291814', midnight: '#111d35', wine: '#422136', teal: '#125359', rust: '#742f29', plumgray: '#49333b',
  tan: '#a28879', cream: '#f3ef7d', crimson: '#be1250', tangerine: '#ff6c24', lime: '#a8e72e', jade: '#00b543',
  cobalt: '#065ab5', mauve: '#754665', salmon: '#ff6e59', apricot: '#ff9d81',
};
const PAL = Object.values(P).map(h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16), h]);
export function nearest(col) {
  let r, g, b;
  if (col.startsWith('#')) { r = parseInt(col.slice(1, 3), 16); g = parseInt(col.slice(3, 5), 16); b = parseInt(col.slice(5, 7), 16); }
  else [r, g, b] = col.match(/\d+/g).map(Number);
  let best = PAL[0], bd = Infinity;
  for (const p of PAL) { const d = (p[0] - r) ** 2 * 0.3 + (p[1] - g) ** 2 * 0.59 + (p[2] - b) ** 2 * 0.11; if (d < bd) { bd = d; best = p; } }
  return best[3];
}
// Dark/light partners for shading inside the palette.
export const DARK = {
  [P.blue]: P.cobalt, [P.pink]: P.mauve, [P.green]: P.forest, [P.orange]: P.brown, [P.lavender]: P.plumgray, [P.red]: P.crimson,
  [P.yellow]: P.orange, [P.tangerine]: P.rust, [P.lime]: P.jade, [P.cobalt]: P.navy, [P.crimson]: P.wine, [P.apricot]: P.salmon,
  [P.white]: P.silver, [P.silver]: P.slate, [P.slate]: P.plumgray, [P.plumgray]: P.ink, [P.teal]: P.midnight, [P.rust]: P.ink,
  [P.forest]: P.teal, [P.jade]: P.forest, [P.brown]: P.rust, [P.navy]: P.midnight, [P.mauve]: P.wine, [P.wine]: P.ink,
  [P.plum]: P.wine, [P.salmon]: P.crimson, [P.tan]: P.slate, [P.cream]: P.yellow, [P.peach]: P.apricot, [P.midnight]: P.black,
  [P.ink]: P.black, [P.black]: P.black,
};
export const dark = (c) => DARK[c] || P.black;

// ------------------------------------------------------------------ 5x7 font
const G = {
  A: '01110 10001 10001 10001 11111 10001 10001', B: '11110 10001 10001 11110 10001 10001 11110',
  C: '01110 10001 10000 10000 10000 10001 01110', D: '11100 10010 10001 10001 10001 10010 11100',
  E: '11111 10000 10000 11110 10000 10000 11111', F: '11111 10000 10000 11110 10000 10000 10000',
  G: '01110 10001 10000 10111 10001 10001 01111', H: '10001 10001 10001 11111 10001 10001 10001',
  I: '01110 00100 00100 00100 00100 00100 01110', J: '00111 00010 00010 00010 00010 10010 01100',
  K: '10001 10010 10100 11000 10100 10010 10001', L: '10000 10000 10000 10000 10000 10000 11111',
  M: '10001 11011 10101 10101 10001 10001 10001', N: '10001 10001 11001 10101 10011 10001 10001',
  O: '01110 10001 10001 10001 10001 10001 01110', P: '11110 10001 10001 11110 10000 10000 10000',
  Q: '01110 10001 10001 10001 10101 10010 01101', R: '11110 10001 10001 11110 10100 10010 10001',
  S: '01111 10000 10000 01110 00001 00001 11110', T: '11111 00100 00100 00100 00100 00100 00100',
  U: '10001 10001 10001 10001 10001 10001 01110', V: '10001 10001 10001 10001 10001 01010 00100',
  W: '10001 10001 10001 10101 10101 10101 01010', X: '10001 10001 01010 00100 01010 10001 10001',
  Y: '10001 10001 10001 01010 00100 00100 00100', Z: '11111 00001 00010 00100 01000 10000 11111',
  0: '01110 10001 10011 10101 11001 10001 01110', 1: '00100 01100 00100 00100 00100 00100 01110',
  2: '01110 10001 00001 00010 00100 01000 11111', 3: '11111 00010 00100 00010 00001 10001 01110',
  4: '00010 00110 01010 10010 11111 00010 00010', 5: '11111 10000 11110 00001 00001 10001 01110',
  6: '00110 01000 10000 11110 10001 10001 01110', 7: '11111 00001 00010 00100 01000 01000 01000',
  8: '01110 10001 10001 01110 10001 10001 01110', 9: '01110 10001 10001 01111 00001 00010 01100',
  ' ': '00000 00000 00000 00000 00000 00000 00000', '.': '00000 00000 00000 00000 00000 01100 01100',
  ',': '00000 00000 00000 00000 01100 00100 01000', "'": '01100 00100 01000 00000 00000 00000 00000',
  '-': '00000 00000 00000 11111 00000 00000 00000', '/': '00000 00001 00010 00100 01000 10000 00000',
  '&': '01100 10010 10100 01000 10101 10010 01101', '(': '00010 00100 01000 01000 01000 00100 00010',
  ')': '01000 00100 00010 00010 00010 00100 01000', ':': '00000 01100 01100 00000 01100 01100 00000',
  '!': '00100 00100 00100 00100 00100 00000 00100', '?': '01110 10001 00001 00010 00100 00000 00100',
  '+': '00000 00100 00100 11111 00100 00100 00000', '$': '00100 01111 10100 01110 00101 11110 00100',
  '#': '01010 01010 11111 01010 11111 01010 01010', '%': '11000 11001 00010 00100 01000 10011 00011',
  '=': '00000 00000 11111 00000 11111 00000 00000', '<': '00010 00100 01000 10000 01000 00100 00010',
  '>': '01000 00100 00010 00001 00010 00100 01000', '_': '00000 00000 00000 00000 00000 00000 11111',
  '"': '01010 01010 01010 00000 00000 00000 00000', '*': '00000 00100 10101 01110 10101 00100 00000',
  '✓': '00000 00001 00011 10110 11100 01000 00000', '★': '00100 00100 11111 01110 01110 11011 10001',
  '↻': '01101 10011 10111 10000 10001 10001 01110', '·': '00000 00000 00000 01100 01100 00000 00000',
};
const GLYPH = {};
for (const [k, v] of Object.entries(G)) GLYPH[k] = v.split(' ').map(r => [...r].map(c => c === '1'));

export function textWidth(s, scale = 1) { return s.length ? (s.length * 6 - 1) * scale : 0; }
// Draw text in *pixel space* (integer coordinates). Optional 1px drop shadow.
export function drawText(ctx, s, x, y, color, { scale = 1, shadow = P.black, align = 'left' } = {}) {
  s = s.toUpperCase();
  let cx = Math.round(align === 'center' ? x - textWidth(s, scale) / 2 : align === 'right' ? x - textWidth(s, scale) : x);
  y = Math.round(y);
  const paint = (ox, oy, col) => {
    ctx.fillStyle = col;
    let px = cx + ox;
    for (const ch of s) {
      const g = GLYPH[ch] || GLYPH['?'];
      for (let r = 0; r < 7; r++) for (let c = 0; c < 5; c++) if (g[r][c]) ctx.fillRect(px + c * scale, oy + y + r * scale, scale, scale);
      px += 6 * scale;
    }
  };
  if (shadow) paint(scale, scale, shadow);
  paint(0, 0, color);
}
export function wrapText(s, maxW, scale = 1) {
  const words = s.toUpperCase().split(/\s+/), lines = [];
  let cur = '';
  for (const w of words) {
    const t = cur ? cur + ' ' + w : w;
    if (textWidth(t, scale) > maxW && cur) { lines.push(cur); cur = w; } else cur = t;
  }
  if (cur) lines.push(cur);
  return lines;
}

// ------------------------------------------------------------------ sprites
// A sprite is rows of characters; each char maps to a colour (or '.' = transparent).
export function makeSprite(rows, colors) {
  const h = rows.length, w = rows[0].length;
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const x = c.getContext('2d');
  rows.forEach((row, y) => [...row].forEach((ch, i) => {
    if (ch === '.' || !colors[ch]) return;
    x.fillStyle = colors[ch]; x.fillRect(i, y, 1, 1);
  }));
  return c;
}
export function flipX(src) {
  const c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
  const x = c.getContext('2d'); x.translate(src.width, 0); x.scale(-1, 1); x.drawImage(src, 0, 0);
  return c;
}
// Nearest-neighbour rotation into a square canvas (the classic chunky rotated-sprite look).
export function rotated(src, angle) {
  const s = Math.ceil(Math.hypot(src.width, src.height)) + 2;
  const c = document.createElement('canvas'); c.width = c.height = s;
  const x = c.getContext('2d');
  x.imageSmoothingEnabled = false;
  // rotate pixel by pixel (inverse mapping) so no blended colours appear
  const sx = src.getContext('2d').getImageData(0, 0, src.width, src.height).data;
  const out = x.createImageData(s, s);
  const cos = Math.cos(-angle), sin = Math.sin(-angle), cx = s / 2, cy = s / 2, hw = src.width / 2, hh = src.height / 2;
  for (let y = 0; y < s; y++) for (let xx = 0; xx < s; xx++) {
    const dx = xx + 0.5 - cx, dy = y + 0.5 - cy;
    const u = Math.floor(dx * cos - dy * sin + hw), v = Math.floor(dx * sin + dy * cos + hh);
    if (u < 0 || v < 0 || u >= src.width || v >= src.height) continue;
    const si = (v * src.width + u) * 4, di = (y * s + xx) * 4;
    if (!sx[si + 3]) continue;
    out.data[di] = sx[si]; out.data[di + 1] = sx[si + 1]; out.data[di + 2] = sx[si + 2]; out.data[di + 3] = 255;
  }
  x.putImageData(out, 0, 0);
  return c;
}

const PERSON = {
  down: [['..HHH..', '.HHHHH.', '.HSSSH.', '..SSS..', '.CCCCC.', 'C.CCC.C', 'S.CCC.S', '..L.L..', '..L.L..'],
    ['..HHH..', '.HHHHH.', '.HSSSH.', '..SSS..', '.CCCCC.', 'C.CCC.C', 'S.CCC.S', '.L...L.', '.L.....']],
  up: [['..HHH..', '.HHHHH.', '.HHHHH.', '..HHH..', '.CCCCC.', 'C.CCC.C', 'S.CCC.S', '..L.L..', '..L.L..'],
    ['..HHH..', '.HHHHH.', '.HHHHH.', '..HHH..', '.CCCCC.', 'C.CCC.C', 'S.CCC.S', '.L...L.', '.....L.']],
  right: [['..HHH..', '.HHHHH.', '.HHSSS.', '..SSS..', '..CCC..', '..CCCS.', '..CCC..', '..L.L..', '..L.L..'],
    ['..HHH..', '.HHHHH.', '.HHSSS.', '..SSS..', '..CCC..', '.SCCC..', '..CCC..', '.L...L.', 'L.....L']],
};
const CAR = ['.KKKKKKKKKKKKKK.', 'KRBBBBBBBBBBBBYK', 'KBBDGGGBBBGGGDBK', 'KBBDGGGBBBGGGDBK', 'KBBDGGGDDDGGGDBK',
  'KBBDGGGBBBGGGDBK', 'KBBDGGGBBBGGGDBK', 'KRBBBBBBBBBBBBYK', '.KKKKKKKKKKKKKK.'];
const COP = [['.KKKKKKKKKKKKKK.', 'KRWWWWWWWWWWWWYK', 'KWWKGGGWAWGGGKWK', 'KWWKGGGWAWGGGKWK', 'KKKKGGGKKKGGGKKK',
  'KWWKGGGWUWGGGKWK', 'KWWKGGGWUWGGGKWK', 'KRWWWWWWWWWWWWYK', '.KKKKKKKKKKKKKK.']];
export const TREE = ['...KKKK...', '..KGGGGK..', '.KGLLGGGK.', 'KGLGGGGGGK', 'KGGGGGLGGK', 'KGGGGGGGGK', '.KGGGLGGK.', '..KGGGGK..', '...KTTK...', '....TT....'];

const cache = new Map();
function cached(key, make) { if (!cache.has(key)) cache.set(key, make()); return cache.get(key); }

export function personSprite(dir, frame, outfit, hair = P.wine, skin = P.peach, badge = false) {
  frame = Number.isFinite(frame) ? ((Math.floor(frame) % 2) + 2) % 2 : 0;   // only two walk frames, never negative
  return cached(`p|${dir}|${frame}|${outfit}|${hair}|${skin}|${badge}`, () => {
    const d = dir === 'left' ? 'right' : dir;
    const s = makeSprite(PERSON[d][frame], { H: hair, S: skin, C: outfit, L: P.navy });
    if (badge && d !== 'up') { const x = s.getContext('2d'); x.fillStyle = P.yellow; x.fillRect(d === 'right' ? 3 : 2, 4, 1, 1); }
    return dir === 'left' ? flipX(s) : s;
  });
}
export const DIRS = 16;
export function carSprite(color, dirIndex) {
  return cached(`c|${color}|${dirIndex}`, () => rotated(
    makeSprite(CAR, { K: P.black, B: color, D: dark(color), G: P.navy, Y: P.yellow, R: P.red }), dirIndex * Math.PI * 2 / DIRS));
}
export function copSprite(dirIndex, frame) {
  return cached(`cop|${dirIndex}|${frame}`, () => rotated(
    makeSprite(COP[0], { K: P.black, W: P.white, G: P.navy, Y: P.yellow, R: P.red, A: frame === 2 ? P.crimson : frame ? P.blue : P.red, U: frame === 2 ? P.cobalt : frame ? P.red : P.blue }),
    dirIndex * Math.PI * 2 / DIRS));
}
export function treeSprite() { return cached('tree', () => makeSprite(TREE, { K: P.teal, G: P.forest, L: P.green, T: P.rust })); }
export function dirIndex(angle) { return ((Math.round(angle / (Math.PI * 2 / DIRS)) % DIRS) + DIRS) % DIRS; }

// Dithered light pool (ordered Bayer 4x4) for street lamps.
const BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]];
export function lightPool(r, color = P.yellow, strength = 0.45) {
  return cached(`lp|${r}|${color}|${strength}`, () => {
    const c = document.createElement('canvas'); c.width = c.height = r * 2;
    const x = c.getContext('2d'); x.fillStyle = color;
    for (let y = 0; y < r * 2; y++) for (let i = 0; i < r * 2; i++) {
      const d = Math.hypot(i + 0.5 - r, y + 0.5 - r) / r;
      if (d >= 1) continue;
      if (BAYER[y % 4][i % 4] / 16 < strength * (1 - d) ** 1.4) x.fillRect(i, y, 1, 1);
    }
    return c;
  });
}

// ------------------------------------------------------------------ UI icons (inline SVG)
const ICONS = {
  lock: { rows: ['..KKKK..', '.KSSSSK.', '.KS..SK.', '.KS..SK.', 'KKKKKKKK', 'KYYYYYYK', 'KYYKKYYK', 'KYYKKYYK', 'KYYYYYYK', 'KKKKKKKK'], c: { K: P.black, S: P.silver, Y: P.orange } },
  unlock: { rows: ['..KKKK..', '.KSSSSK.', '.KS..SK.', '.KS.....', 'KKKKKKKK', 'KGGGGGGK', 'KGGKKGGK', 'KGGKKGGK', 'KGGGGGGK', 'KKKKKKKK'], c: { K: P.black, S: P.silver, G: P.green } },
  jam: { rows: ['...KK...', '..KRRK..', '..KRRK..', '.KRWWRK.', '.KRWWRK.', 'KRRWWRRK', 'KRRRRRRK', 'KRRWWRRK', 'KRRRRRRK', 'KKKKKKKK'], c: { K: P.black, R: P.red, W: P.white } },
  fire: { rows: ['...R....', '...RR...', '..RRR.R.', '.RROR.RR', '.RROORRR', 'RROYYORR', 'RROYYOR.', '.ROYYOR.', '..RRRR..'], c: { R: P.red, O: P.orange, Y: P.yellow } },
  car: { rows: ['..KKKKK...', '.KBGGGBK..', 'KBBBBBBBKK', 'KBBBBBBBBK', 'KKWKKKKWKK', '..K....K..'], c: { K: P.black, B: P.red, G: P.blue, W: P.silver } },
  shirt: { rows: ['.KK..KK.', 'KCCKKCCK', 'KCCCCCCK', '.KCCCCK.', '.KCCCCK.', '.KCCCCK.', '.KKKKKK.'], c: { K: P.black, C: P.blue } },
  spark: { rows: ['...Y....', '...Y....', '..YWY...', 'YYWWWYY.', '..YWY..Y', '...Y...Y', '...Y..YWY', '.......Y'].map(r => r.padEnd(9, '.')), c: { Y: P.yellow, W: P.white } },
  sound: { rows: ['...K...K.', '..KK..K..', 'KKWK.K..K', 'KWWK.K..K', 'KWWK.K..K', 'KKWK.K..K', '..KK..K..', '...K...K.'], c: { K: P.white, W: P.silver } },
  mute: { rows: ['...K.....', '..KK.....', 'KKWK.R..R', 'KWWK..RR.', 'KWWK..RR.', 'KKWK.R..R', '..KK.....', '...K.....'], c: { K: P.white, W: P.silver, R: P.red } },
  coin: { rows: ['..KKKK..', '.KYYYYK.', 'KYYKKYOK', 'KYKYYYOK', 'KYYKKYOK', 'KYYYYKOK', 'KYKKKYOK', '.KOOOOK.', '..KKKK..'], c: { K: P.black, Y: P.yellow, O: P.orange } },
  star: { rows: ['...KK...', '...YY...', 'KKKYYKKK', '.KYYYYK.', '..KYYK..', '.KYKKYK.', '.KK..KK.'], c: { K: P.black, Y: P.yellow } },
  pin: { rows: ['.KKKK.', 'KRRRRK', 'KRWWRK', 'KRWWRK', '.KRRK.', '..KK..'], c: { K: P.black, R: P.red, W: P.white } },
  bug: { rows: ['.K....K.', '..K..K..', '.KRRRRK.', 'KRRKKRRK', '.KRRRRK.', 'KRKRRKRK', '.KRRRRK.', 'K.KKKK.K'], c: { K: P.black, R: P.red } },
  fixer: { rows: ['...KKKK...', '..KHHHHK..', '..KRRRRK..', 'KKKKKKKKKK', '.KSSSSSSK.', '.KGGSKGGK.', '.KSSSSSSK.', '.KSSKKSSK.', '..KSSSSK..', '.KCCWWCCK.', 'KCCCWWCCCK'],
    c: { K: P.black, H: P.slate, R: P.red, S: P.peach, G: P.blue, C: P.plumgray, W: P.white } },
  flag: { rows: ['KYYYY.', 'KYYYYY', 'KYYYY.', 'K.....', 'K.....', 'K.....'], c: { K: P.white, Y: P.green } },
};
export function icon(name, px = 3, title = '', recolor = null) {
  const base = ICONS[name]; if (!base) return '';
  const ic = recolor ? { rows: base.rows, c: { ...base.c, ...Object.fromEntries(Object.entries(recolor).filter(([k]) => k in base.c)) } } : base;
  const w = Math.max(...ic.rows.map(r => r.length)), h = ic.rows.length;
  const paths = {};
  ic.rows.forEach((row, y) => [...row].forEach((ch, x) => { if (ic.c[ch]) (paths[ic.c[ch]] ||= []).push(`M${x} ${y}h1v1h-1z`); }));
  return `<svg class="pxi" width="${w * px}" height="${h * px}" viewBox="0 0 ${w} ${h}" shape-rendering="crispEdges" aria-hidden="${title ? 'false' : 'true'}">${title ? `<title>${title}</title>` : ''}` +
    Object.entries(paths).map(([c, d]) => `<path fill="${c}" d="${d.join('')}"/>`).join('') + '</svg>';
}
