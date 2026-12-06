// A small dependency-free code editor: textarea + highlighted overlay.
const KW = {
  python: 'and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield',
  javascript: 'break case catch class const continue debugger default delete do else export extends finally for function if import in instanceof let new of return super switch this throw try typeof var void while yield async await',
  java: 'abstract assert break case catch class continue default do else enum extends final finally for if implements import instanceof interface native new package private protected public return static super switch synchronized this throw throws transient try var void volatile while record',
  kotlin: 'as break class continue do else for fun if in interface is object package return super this throw try typealias val var when while by catch constructor init finally private public protected internal override open abstract data sealed lateinit companion inline operator infix suspend import',
  cpp: 'auto break case catch class const constexpr continue default delete do else enum explicit for friend if inline namespace new operator private protected public return sizeof static struct switch template this throw try typedef typename using virtual while',
  go: 'break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var',
  rust: 'as break const continue crate else enum fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait type unsafe use where while dyn',
};
const CONST = {
  python: 'True False None self', javascript: 'true false null undefined NaN Infinity', java: 'true false null',
  kotlin: 'true false null', cpp: 'true false nullptr NULL', go: 'true false nil iota', rust: 'true false None Some Ok Err',
};
const TYPES = {
  python: 'int str float bool list dict set tuple List Dict Set Tuple Optional ListNode TreeNode',
  javascript: 'Map Set Array Object Math Number String JSON',
  java: 'int long double float boolean char byte short String Integer Long Double Boolean Character List ArrayList Map HashMap Set HashSet Deque ArrayDeque Queue PriorityQueue',
  kotlin: 'Int Long Double Boolean Char String IntArray LongArray CharArray Array List MutableList Map HashMap Set Unit Any',
  cpp: 'int long double float bool char void string vector unordered_map unordered_set map set pair queue stack priority_queue deque size_t',
  go: 'int int32 int64 float64 bool byte rune string error',
  rust: 'i32 i64 u32 u64 usize isize f64 bool char str String Vec Option Box Rc RefCell HashMap HashSet BTreeMap VecDeque BinaryHeap',
};
const sets = {};
function wordSets(lang) {
  if (!sets[lang]) sets[lang] = { kw: new Set((KW[lang] || '').split(' ')), con: new Set((CONST[lang] || '').split(' ')), ty: new Set((TYPES[lang] || '').split(' ')) };
  return sets[lang];
}
function tokenRe(lang) {
  const com = lang === 'python' ? '#[^\\n]*' : '//[^\\n]*|/\\*[\\s\\S]*?(?:\\*/|$)';
  let str = '"(?:\\\\.|[^"\\\\\\n])*"?';
  if (lang === 'python') str = '"""[\\s\\S]*?(?:"""|$)|\'\'\'[\\s\\S]*?(?:\'\'\'|$)|' + str + '|\'(?:\\\\.|[^\'\\\\\\n])*\'?';
  else if (lang === 'rust') str += "|'(?:\\\\.|[^'\\\\\\n])'";
  else if (lang === 'javascript' || lang === 'go') str += '|`(?:\\\\.|[^`\\\\])*`?|\'(?:\\\\.|[^\'\\\\\\n])*\'?';
  else str += '|\'(?:\\\\.|[^\'\\\\\\n])*\'?';
  return new RegExp(`(${com})|(${str})|(\\b\\d[\\w.]*)|([A-Za-z_$][\\w$]*)`, 'g');
}
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

export function highlight(code, lang) {
  const re = tokenRe(lang), ws = wordSets(lang);
  let out = '', last = 0, m;
  while ((m = re.exec(code))) {
    out += esc(code.slice(last, m.index));
    const t = esc(m[0]);
    if (m[1]) out += `<span class="tk-com">${t}</span>`;
    else if (m[2]) out += `<span class="tk-str">${t}</span>`;
    else if (m[3]) out += `<span class="tk-num">${t}</span>`;
    else {
      const w = m[4];
      if (ws.kw.has(w)) out += `<span class="tk-kw">${t}</span>`;
      else if (ws.con.has(w)) out += `<span class="tk-con">${t}</span>`;
      else if (ws.ty.has(w) || /^[A-Z][a-z0-9]/.test(w)) out += `<span class="tk-ty">${t}</span>`;
      else if (/^\s*\(/.test(code.slice(re.lastIndex, re.lastIndex + 3))) out += `<span class="tk-fn">${t}</span>`;
      else out += t;
    }
    last = re.lastIndex;
  }
  return out + esc(code.slice(last));
}

const PAIRS = { '(': ')', '[': ']', '{': '}', '"': '"', "'": "'", '`': '`' };
const CLOSERS = new Set([')', ']', '}']);
const COMMENT = { python: '#', javascript: '//', java: '//', kotlin: '//', cpp: '//', go: '//', rust: '//' };
const IND = '    ';

export class CodeEditor {
  constructor(host, { readOnly = false, breakpoints = false } = {}) {
    this.lang = 'python';
    this.readOnly = readOnly;
    this.bps = new Set();
    this.bpListeners = [];
    this.execLine = null;
    this.el = document.createElement('div');
    this.el.className = 'ed' + (readOnly ? ' ro' : '');
    this.el.innerHTML = '<div class="ed-gutter"><div class="ed-lines"></div></div><div class="ed-main"><div class="ed-exec hidden"></div><pre></pre><textarea spellcheck="false" autocapitalize="off" autocomplete="off" autocorrect="off" wrap="off"></textarea></div>';
    if (breakpoints) this.el.classList.add('bp-on');
    host.appendChild(this.el);
    this.lines = this.el.querySelector('.ed-lines');
    this.exec = this.el.querySelector('.ed-exec');
    if (breakpoints) {
      this.lines.addEventListener('mousedown', (e) => {
        const d = e.target.closest('.ed-lines > div'); if (!d) return;
        e.preventDefault();
        const n = [...this.lines.children].indexOf(d) + 1;
        if (this.bps.has(n)) this.bps.delete(n); else this.bps.add(n);
        this.paintGutter();
        this.bpListeners.forEach(f => f(new Set(this.bps)));
      });
    }
    this.pre = this.el.querySelector('pre');
    this.ta = this.el.querySelector('textarea');
    this.ta.readOnly = readOnly;
    this.listeners = [];
    this.nLines = 0;
    this.ta.addEventListener('input', () => { this.render(); this.listeners.forEach(f => f(this.ta.value)); });
    this.ta.addEventListener('scroll', () => this.sync());
    this.ta.addEventListener('keydown', (e) => this.onKey(e));
    for (const ev of ['keyup', 'click', 'focus']) this.ta.addEventListener(ev, () => this.markLine());
  }
  onChange(f) { this.listeners.push(f); }
  get value() { return this.ta.value; }
  setValue(v, lang) {
    if (lang) this.lang = lang;
    this.ta.value = v;
    this.render();
    this.ta.scrollTop = 0; this.ta.scrollLeft = 0; this.sync();
  }
  focus() { this.ta.focus(); }
  render() {
    this.pre.innerHTML = highlight(this.ta.value, this.lang) + '\n';
    const n = this.ta.value.split('\n').length;
    if (n !== this.nLines) {
      this.nLines = n;
      let h = '';
      for (let i = 1; i <= n; i++) h += `<div>${i}</div>`;
      this.lines.innerHTML = h;
      this.curLine = null;
      this.paintGutter();
    }
    this.sync(); this.markLine();
  }
  sync() {
    this.pre.style.transform = `translate(${-this.ta.scrollLeft}px, ${-this.ta.scrollTop}px)`;
    this.lines.style.transform = `translateY(${-this.ta.scrollTop}px)`;
    if (this.execLine) this.exec.style.transform = `translateY(${(this.execLine - 1) * 20 - this.ta.scrollTop}px)`;
  }
  // ---- debugger support
  onBreakpoints(f) { this.bpListeners.push(f); }
  setBreakpoints(set) { this.bps = new Set(set); this.paintGutter(); }
  paintGutter() {
    [...this.lines.children].forEach((d, i) => {
      d.classList.toggle('bp', this.bps.has(i + 1));
      d.classList.toggle('exec', this.execLine === i + 1);
    });
  }
  setExecLine(line, kind = 'line') {
    this.execLine = line || null;
    this.exec.classList.toggle('hidden', !line);
    this.exec.className = 'ed-exec' + (line ? ' ' + kind : ' hidden');
    if (line) {
      const top = (line - 1) * 20, ta = this.ta;
      if (top < ta.scrollTop + 20 || top > ta.scrollTop + ta.clientHeight - 60) ta.scrollTop = Math.max(0, top - ta.clientHeight / 3);
    }
    this.sync(); this.paintGutter();
  }
  markLine() {
    const ln = this.ta.value.slice(0, this.ta.selectionStart).split('\n').length;
    if (ln === this.curLine) return;
    this.lines.children[this.curLine - 1]?.classList.remove('cur');
    this.lines.children[ln - 1]?.classList.add('cur');
    this.curLine = ln;
  }
  // Replace [a, b) with text using execCommand so native undo/redo keeps working.
  insert(text, a = this.ta.selectionStart, b = this.ta.selectionEnd, caret = null) {
    const ta = this.ta;
    ta.focus();
    ta.setSelectionRange(a, b);
    let ok = false;
    try { ok = document.execCommand('insertText', false, text); } catch (_) { ok = false; }
    if (!ok) { ta.setRangeText(text, a, b, 'end'); ta.dispatchEvent(new Event('input')); }
    if (caret !== null) ta.setSelectionRange(a + caret, a + caret);
  }
  lineRange(a, b) {
    const v = this.ta.value;
    const s = v.lastIndexOf('\n', a - 1) + 1;
    let e = v.indexOf('\n', b > a && v[b - 1] === '\n' ? b - 1 : b);
    if (e < 0) e = v.length;
    return [s, e];
  }
  onKey(e) {
    if (this.readOnly) return;
    const ta = this.ta, v = ta.value, a = ta.selectionStart, b = ta.selectionEnd;
    const mod = e.ctrlKey || e.metaKey;
    if (e.key === 'Escape') { ta.blur(); e.stopPropagation(); return; }
    if (e.key === 'Tab') {
      e.preventDefault();
      if (a === b && !e.shiftKey) return this.insert(IND);
      const [s, en] = this.lineRange(a, b);
      const block = v.slice(s, en).split('\n');
      const out = block.map(l => e.shiftKey ? l.replace(/^( {1,4}|\t)/, '') : IND + l).join('\n');
      this.insert(out, s, en);
      ta.setSelectionRange(s, s + out.length);
      return;
    }
    if (mod && e.key === '/') {
      e.preventDefault();
      const c = COMMENT[this.lang] || '//';
      const [s, en] = this.lineRange(a, b);
      const block = v.slice(s, en).split('\n');
      const all = block.every(l => !l.trim() || l.trim().startsWith(c));
      const out = block.map(l => {
        if (!l.trim()) return l;
        if (all) return l.replace(new RegExp('^(\\s*)' + c.replace(/\//g, '\\/') + ' ?'), '$1');
        const ind = l.match(/^\s*/)[0];
        return ind + c + ' ' + l.slice(ind.length);
      }).join('\n');
      this.insert(out, s, en);
      ta.setSelectionRange(s, s + out.length);
      return;
    }
    if (mod || e.altKey) return;
    if (e.key === 'Enter') {
      e.preventDefault();
      const ls = v.lastIndexOf('\n', a - 1) + 1;
      const line = v.slice(ls, a);
      const ind = line.match(/^\s*/)[0];
      const prev = v[a - 1], next = v[a];
      const opens = prev && '{[('.includes(prev);
      const pyColon = this.lang === 'python' && /:\s*(#.*)?$/.test(line);
      if (opens && next && PAIRS[prev] === next) {
        return this.insert('\n' + ind + IND + '\n' + ind, a, b, 1 + ind.length + IND.length);
      }
      return this.insert('\n' + ind + (opens || pyColon ? IND : ''), a, b);
    }
    if (e.key === 'Backspace' && a === b && a > 0) {
      const prev = v[a - 1], next = v[a];
      if (PAIRS[prev] && PAIRS[prev] === next) { e.preventDefault(); return this.insert('', a - 1, a + 1); }
      const ls = v.lastIndexOf('\n', a - 1) + 1;
      const before = v.slice(ls, a);
      if (before.length >= 4 && /^ +$/.test(before) && before.length % 4 === 0) { e.preventDefault(); return this.insert('', a - 4, a); }
      return;
    }
    if (CLOSERS.has(e.key) && a === b && v[a] === e.key) { e.preventDefault(); ta.setSelectionRange(a + 1, a + 1); return; }
    if (e.key in PAIRS) {
      const k = e.key, close = PAIRS[k];
      const isQuote = k === '"' || k === "'" || k === '`';
      if (isQuote) {
        if (k === "'" && this.lang === 'rust') return;
        if (k === '`' && !(this.lang === 'javascript' || this.lang === 'go')) return;
        if (a === b && v[a] === k) { e.preventDefault(); ta.setSelectionRange(a + 1, a + 1); return; }
        if (a === b && /[\w\\]/.test(v[a - 1] || '')) return;
      }
      if (a !== b) { e.preventDefault(); const sel = v.slice(a, b); this.insert(k + sel + close, a, b); ta.setSelectionRange(a + 1, b + 1); return; }
      const next = v[a];
      if (!next || /[\s)\]},;:]/.test(next)) { e.preventDefault(); this.insert(k + close, a, b, 1); }
    }
  }
}
