// Tiny synthesized sound effects (no audio files).
let ac = null;
let muted = localStorage.getItem('hc-muted') === '1';

function audio() {
  if (!ac) ac = new (window.AudioContext || window.webkitAudioContext)();
  if (ac.state === 'suspended') ac.resume();
  return ac;
}
function tone(freq, dur, { type = 'square', vol = 0.05, at = 0, slide = 0 } = {}) {
  const a = audio(), t = a.currentTime + at;
  const o = a.createOscillator(), g = a.createGain();
  o.type = type; o.frequency.setValueAtTime(freq, t);
  if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(30, freq + slide), t + dur);
  g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  o.connect(g); g.connect(a.destination); o.start(t); o.stop(t + dur + 0.02);
}
const SOUNDS = {
  unlock: () => { tone(988, 0.06); tone(1480, 0.08, { at: 0.05, vol: 0.04 }); },
  fail: () => { tone(180, 0.28, { type: 'sawtooth', vol: 0.06, slide: -80 }); },
  cash: () => [523, 659, 784, 1047, 1319].forEach((f, i) => tone(f, 0.12, { at: i * 0.07, type: 'triangle', vol: 0.07 })),
  level: () => [392, 523, 659, 784, 1047, 1568].forEach((f, i) => tone(f, 0.18, { at: i * 0.09, type: 'square', vol: 0.045 })),
  click: () => tone(700, 0.03, { vol: 0.03 }),
  bump: () => tone(90, 0.15, { type: 'sawtooth', vol: 0.06, slide: -40 }),
  siren: () => { for (let i = 0; i < 4; i++) tone(i % 2 ? 700 : 950, 0.18, { at: i * 0.18, type: 'sine', vol: 0.04 }); },
};
export const sfx = {
  play(name) { if (!muted && SOUNDS[name]) try { SOUNDS[name](); } catch (_) { /* audio blocked */ } },
  toggle() { muted = !muted; localStorage.setItem('hc-muted', muted ? '1' : '0'); return muted; },
  get muted() { return muted; },
};
