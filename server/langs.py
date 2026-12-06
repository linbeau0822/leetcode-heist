"""Per-language code generation: starter code, test harnesses and build/run commands.

Every harness speaks the same tiny protocol on stdout so the runner can parse it:
    \x1eBEGIN <i>\n                  test i starts (anything printed after this is the user's stdout)
    \x1eEND <i> <ms> <json>\n        test i finished; <json> is the serialized return value
    \x1eERR <i> <json-string>\n      test i raised / panicked
"""
import json
import os
import re
import shutil

from typesys import INT_MIN, LONG_MIN, snake, uses_node


# ---------------------------------------------------------------- helpers

def _esc(s, quote, ctrl, dollar=False):
    out = []
    for ch in s:
        o = ord(ch)
        if ch == quote or ch == "\\":
            out.append("\\" + ch)
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif o < 32 or o == 127:
            out.append(ctrl(o))
        elif dollar and ch == "$":
            out.append("\\$")
        else:
            out.append(ch)
    return quote + "".join(out) + quote


def fmt_double(v):
    r = repr(float(v))
    if "inf" in r or "nan" in r:
        raise ValueError("infinite / NaN values are not supported in tests")
    if "." not in r and "e" not in r:
        r += ".0"
    return r


def _types(fn):
    if fn.design:
        for m in [fn.ctor] + fn.mlist:
            for p in m.params:
                yield p.t
            yield m.ret
    else:
        for p in fn.P:
            yield p.t
        yield fn.ret


def _uses(fn, name):
    return any(uses_node(t, name) for t in _types(fn))


def _roles(fn):
    return [(k, p.role, p.target_idx) for k, p in enumerate(fn.P) if p.role]


def _out_pos(fn):
    """Index of the in-place output among the arguments actually passed."""
    if fn.out_arg is None:
        return None
    return [k for k, _ in fn.call_params].index(fn.out_arg)


def _void_methods(fn):
    return sorted(m.name for m in fn.mlist if m.ret[0] == "void")


def _cap(name):
    return name[:1].upper() + name[1:]


def _count_lines(s):
    return s.count("\n")


class Program:
    def __init__(self, files, run, compile=None, fixer=None):
        self.files = files
        self.compile = compile
        self.run = run
        self.fixer = fixer or (lambda s: s)


def line_fixer(pattern, display, offset, nlines, fmt="{d}:{n}"):
    rx = re.compile(pattern)

    def fix(text):
        def rep(m):
            n = int(m.group(1)) - offset
            if 1 <= n <= nlines:
                return fmt.format(d=display, n=n)
            return fmt.format(d="harness", n=m.group(1))
        return rx.sub(rep, text)
    return fix


class Lang:
    id = name = ext = None
    tools = ()
    comment = "//"

    def available(self):
        return all(shutil.which(t) for t in self.tools)

    def supports(self, fn):
        return True

    def node_comment(self, fn):
        return ""


# ================================================================= Python

PY_PRELUDE = '''from typing import *
import collections, heapq, math, bisect, itertools, functools, string, re, sys
from collections import defaultdict, deque, Counter, OrderedDict
from functools import lru_cache, cache, reduce
from heapq import heappush, heappop, heapify
from math import inf, gcd, sqrt, ceil, floor
class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next
class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right
'''

PY_NODE = '''class Node:
    def __init__(self, val=0, neighbors=None):
        self.val = val
        self.neighbors = neighbors if neighbors is not None else []
    def __repr__(self):
        return 'Node(%r, neighbors=%r)' % (self.val, [getattr(n, 'val', n) for n in self.neighbors])
'''

# Helpers shared by the test harness and the debugger (both define __mkl/__mkt/__conv first).
PY_EXTRA = r'''
def __cyc(h, pos):
    if pos < 0 or h is None:
        return
    ns = []
    while h is not None:
        ns.append(h); h = h.next
    ns[-1].next = ns[pos]
def __find(r, v):
    st = [r]
    while st:
        n = st.pop()
        if n is None:
            continue
        if n.val == v:
            return n
        st.append(n.left); st.append(n.right)
    raise ValueError('no node with value %r in the tree' % (v,))
def __prep(a, roles, passed):
    for k, role, t in roles:
        if role == 'cycle':
            __cyc(a[t], a[k])
        else:
            a[k] = __find(a[t], a[k])
    return [a[k] for k in passed]
def __ops(cls, ops, args, voids):
    o = cls(*args[0])
    out = [None]
    for op, a in zip(ops[1:], args[1:]):
        r = getattr(o, op)(*a)
        out.append(None if op in voids else __conv(r))
    return out
def __rt(cls, names, x, must_str):
    for i, n in enumerate(names):
        x = getattr(cls(), n)(x)
        if i < len(names) - 1 and must_str and not isinstance(x, str):
            raise TypeError('%s must return a string, got %s' % (n, type(x).__name__))
    return x
'''

PY_GRAPH = r'''
__GKEEP, __GIN = [], set()
def __mkg(adj):
    if not adj:
        return None
    ns = [Node(i + 1) for i in range(len(adj))]
    for i, nb in enumerate(adj):
        ns[i].neighbors = [ns[x - 1] for x in nb]
    __GKEEP.extend(ns)
    __GIN.update(id(n) for n in ns)
    return ns[0]
def __serg(n):
    if n is None:
        return []
    seen, q, i = {id(n)}, [n], 0
    while i < len(q) and len(q) < 100000:
        c = q[i]; i += 1
        for m in c.neighbors:
            if id(m) not in seen:
                seen.add(id(m)); q.append(m)
    if seen & __GIN:
        return 'not a deep copy: the returned graph reuses nodes from the input'
    q.sort(key=lambda c: c.val)
    return [[m.val for m in c.neighbors] for c in q]
'''

PY_HARNESS = r'''

import json as __hj, sys as __hs, time as __ht, traceback as __htb
__hs.setrecursionlimit(200000)
def __mkl(a):
    h = None
    for x in reversed(a):
        h = ListNode(x, h)
    return h
def __mkt(a):
    if not a:
        return None
    root = TreeNode(a[0]); q = [root]; i = 1; qi = 0
    while i < len(a) and qi < len(q):
        n = q[qi]; qi += 1
        if i < len(a) and a[i] is not None:
            n.left = TreeNode(a[i]); q.append(n.left)
        i += 1
        if i < len(a) and a[i] is not None:
            n.right = TreeNode(a[i]); q.append(n.right)
        i += 1
    return root
def __serl(n):
    out = []
    while n is not None and len(out) < 100000:
        out.append(n.val); n = n.next
    return out
def __sert(n):
    if n is None:
        return []
    out = []; q = [n]; i = 0
    while i < len(q) and len(q) < 400000:
        c = q[i]; i += 1
        if c is None:
            out.append(None); continue
        out.append(c.val); q.append(c.left); q.append(c.right)
    while out and out[-1] is None:
        out.pop()
    return out
def __conv(x):
    if isinstance(x, ListNode): return __serl(x)
    if isinstance(x, TreeNode): return __sert(x)
    if isinstance(x, (list, tuple)): return [__conv(y) for y in x]
    return x
%EXTRA%
__cases = [
%CASES%
]
for __i, __f in enumerate(__cases):
    print('\x1eBEGIN %d' % __i, flush=True)
    try:
        __a = __f()
        __t = __ht.perf_counter()
        __r = %CALL%
        __ms = (__ht.perf_counter() - __t) * 1000
%OUTARG%        print('\x1eEND %d %.3f %s' % (__i, __ms, %SER%), flush=True)
    except BaseException as __e:
        print('\x1eERR %d %s' % (__i, __hj.dumps(__htb.format_exc(limit=-8))), flush=True)
'''


class Python(Lang):
    id, name, ext, tools, comment = "python", "Python 3", "py", ("python3",), "#"
    PRIM = {"int": "int", "long": "int", "double": "float", "bool": "bool", "string": "str", "char": "str"}

    def tname(self, t):
        if t[0] == "prim":
            return self.PRIM[t[1]]
        if t[0] in ("arr", "list"):
            return "List[%s]" % self.tname(t[1])
        return "Optional[%s]" % t[1]

    def lit(self, t, v):
        if t[0] == "prim":
            if t[1] == "double":
                return fmt_double(v)
            return repr(v)
        if t[0] in ("arr", "list"):
            return "[" + ", ".join(self.lit(t[1], x) for x in v) + "]"
        return {"ListNode": "__mkl(%r)", "TreeNode": "__mkt(%r)", "Node": "__mkg(%r)"}[t[1]] % (v,)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += ("# Definition for singly-linked list.\n# class ListNode:\n#     def __init__(self, val=0, next=None):\n"
                  "#         self.val = val\n#         self.next = next\n")
        if _uses(fn, "TreeNode"):
            s += ("# Definition for a binary tree node.\n# class TreeNode:\n#     def __init__(self, val=0, left=None, right=None):\n"
                  "#         self.val = val\n#         self.left = left\n#         self.right = right\n")
        if _uses(fn, "Node"):
            s += ("# Definition for a Node.\n# class Node:\n#     def __init__(self, val = 0, neighbors = None):\n"
                  "#         self.val = val\n#         self.neighbors = neighbors if neighbors is not None else []\n")
        return s

    def _ps(self, params):
        return "".join(", %s: %s" % (p.name, self.tname(p.t)) for p in params if p.passed)

    def starter(self, fn):
        if fn.design:
            out = self.node_comment(fn) + "class %s:\n" % fn.cls
            if fn.roundtrip is None:
                out += "\n    def __init__(self%s):\n        pass\n" % self._ps(fn.ctor.params)
            for m in fn.mlist:
                ret = "None" if m.ret[0] == "void" else self.tname(m.ret)
                out += "\n    def %s(self%s) -> %s:\n        pass\n" % (m.name, self._ps(m.params), ret)
            if fn.roundtrip:
                expr = ", ".join(p.name for p in fn.P)
                for m in fn.roundtrip:
                    expr = "%s.%s(%s)" % (fn.cls.lower(), m.name, expr)
                out += "\n\n# Your %s object will be instantiated and called as such:\n# %s = %s()\n# %s\n" % (
                    fn.cls, fn.cls.lower(), fn.cls, expr)
            else:
                out += "\n\n# Your %s object will be instantiated and called as such:\n# obj = %s(%s)\n" % (
                    fn.cls, fn.cls, ", ".join(p.name for p in fn.ctor.params))
            return out
        if fn.out_arg is not None:
            ret, body = "None", '        """\n        Do not return anything, modify %s in-place instead.\n        """\n        pass\n' % fn.params[fn.out_arg][0]
        else:
            ret, body = self.tname(fn.ret), "        pass\n"
        return self.node_comment(fn) + "class Solution:\n    def %s(self%s) -> %s:\n%s" % (fn.name, self._ps(fn.P), ret, body)

    def setup_call(self, fn, args):
        """-> (expression building the argument list __a, expression computing __r, JSON-ready expression of __r)."""
        if fn.is_ops:
            return (repr(args), "__ops(%s, __a[0], __a[1], %r)" % (fn.cls, set(_void_methods(fn)) or set()), "__r")
        lits = "[" + ", ".join(self.lit(p.value_type, v) for p, v in zip(fn.P, args)) + "]"
        if fn.roundtrip:
            must = fn.roundtrip[0].ret == ("prim", "string")
            return lits, "__rt(%s, %r, *__a, %r)" % (fn.cls, [m.name for m in fn.roundtrip], must), "__conv(__r)"
        if fn.has_roles:
            lits = "__prep(%s, %r, %r)" % (lits, _roles(fn), [k for k, _ in fn.call_params])
        rt = fn.result_type
        ser = {("node", "ListNode"): "__serl(__r)", ("node", "TreeNode"): "__sert(__r)",
               ("node", "Node"): "__serg(__r)"}.get(rt, "__conv(__r)")
        return lits, "Solution().%s(*__a)" % fn.name, ser

    def extra(self, fn):
        return PY_EXTRA + (PY_GRAPH if _uses(fn, "Node") else "")

    def prelude(self, fn):
        return PY_PRELUDE + (PY_NODE if _uses(fn, "Node") else "")

    def build(self, fn, code, cases):
        lines = []
        call = ser = None
        for args in cases:
            a, call, ser = self.setup_call(fn, args)
            lines.append("    lambda: %s," % a)
        if call is None:
            call, ser = "None", "None"
        op = _out_pos(fn)
        outarg = "        __r = __a[%d]\n" % op if op is not None else ""
        code = code.rstrip() + "\n"
        harness = (PY_HARNESS.replace("%CASES%", "\n".join(lines)).replace("%CALL%", call)
                   .replace("%SER%", "__hj.dumps(%s)" % ser).replace("%OUTARG%", outarg).replace("%EXTRA%", self.extra(fn)))
        pre = self.prelude(fn)
        src = pre + code + harness
        fix0 = line_fixer(r'File "[^"]*main\.py", line (\d+)', "solution.py", _count_lines(pre),
                          _count_lines(code), fmt='File "{d}", line {n}')

        def fix(text):
            return re.sub(r'  File "harness", line \d+, in [^\n]+\n(    .*\n)*?(?=  File|\w)', "", fix0(text))
        return Program({"main.py": src}, ["python3", "main.py"], fixer=fix)


# ============================================================= JavaScript

JS_PRELUDE = ("function ListNode(val, next) { this.val = (val===undefined ? 0 : val); this.next = (next===undefined ? null : next); }\n"
              "function TreeNode(val, left, right) { this.val = (val===undefined ? 0 : val); this.left = (left===undefined ? null : left); this.right = (right===undefined ? null : right); }\n")

JS_HARNESS = r'''
;(function () {
const __perf = (typeof performance !== 'undefined') ? performance : require('perf_hooks').performance;
function __mkl(a) { let h = null; for (let i = a.length - 1; i >= 0; i--) h = new ListNode(a[i], h); return h; }
function __mkt(a) {
  if (!a.length) return null;
  const root = new TreeNode(a[0]); const q = [root]; let i = 1, qi = 0;
  while (i < a.length && qi < q.length) {
    const n = q[qi++];
    if (i < a.length && a[i] !== null) { n.left = new TreeNode(a[i]); q.push(n.left); } i++;
    if (i < a.length && a[i] !== null) { n.right = new TreeNode(a[i]); q.push(n.right); } i++;
  }
  return root;
}
function __serl(n) { const o = []; while (n && o.length < 100000) { o.push(n.val); n = n.next; } return o; }
function __sert(n) {
  if (!n) return []; const o = [], q = [n]; let i = 0;
  while (i < q.length && q.length < 400000) { const c = q[i++]; if (!c) { o.push(null); continue; } o.push(c.val); q.push(c.left); q.push(c.right); }
  while (o.length && o[o.length - 1] === null) o.pop(); return o;
}
function __conv(x) {
  if (x === undefined) return null;
  if (x instanceof ListNode) return __serl(x);
  if (x instanceof TreeNode) return __sert(x);
  if (Array.isArray(x) || ArrayBuffer.isView(x)) return Array.from(x, __conv);
  return x;
}
%EXTRA%
const __cases = [
%CASES%
];
for (let __i = 0; __i < __cases.length; __i++) {
  process.stdout.write('\x1eBEGIN ' + __i + '\n');
  try {
    const __a = __cases[__i]();
    const __t = __perf.now();
    let __r = %CALL%;
    const __ms = __perf.now() - __t;
%OUTARG%    process.stdout.write('\x1eEND ' + __i + ' ' + __ms.toFixed(3) + ' ' + %SER% + '\n');
  } catch (e) {
    process.stdout.write('\x1eERR ' + __i + ' ' + JSON.stringify(String((e && e.stack) || e)) + '\n');
  }
}
})();
'''


JS_NODE = ("function _Node(val, neighbors) { this.val = (val===undefined ? 0 : val); "
           "this.neighbors = (neighbors===undefined ? [] : neighbors); }\n")

# Shared by the harness and the debugger (both define __mkl/__mkt/__conv first).
JS_EXTRA = r'''
function __cyc(h, pos) { if (pos < 0 || !h) return; const ns = []; while (h) { ns.push(h); h = h.next; } ns[ns.length - 1].next = ns[pos]; }
function __find(r, v) {
  const st = [r];
  while (st.length) { const n = st.pop(); if (!n) continue; if (n.val === v) return n; st.push(n.left, n.right); }
  throw new Error('no node with value ' + v + ' in the tree');
}
function __prep(a, roles, passed) {
  for (const [k, role, t] of roles) { if (role === 'cycle') __cyc(a[t], a[k]); else a[k] = __find(a[t], a[k]); }
  return passed.map((k) => a[k]);
}
function __ops(cls, ops, args, voids) {
  const o = new cls(...args[0]); const out = [null];
  for (let i = 1; i < ops.length; i++) {
    if (typeof o[ops[i]] !== 'function') throw new TypeError(ops[i] + ' is not a method of your ' + ops[0]);
    const r = o[ops[i]](...args[i]); out.push(voids.includes(ops[i]) ? null : __conv(r));
  }
  return out;
}
function __rt(fns, names, x, mustStr) {
  for (let i = 0; i < fns.length; i++) {
    x = fns[i](x);
    if (i < fns.length - 1 && mustStr && typeof x !== 'string') throw new TypeError(names[i] + ' must return a string, got ' + typeof x);
  }
  return x;
}
'''

JS_GRAPH = r'''
const __GIN = new Set();
function __mkg(adj) {
  if (!adj.length) return null;
  const ns = adj.map((_, i) => new _Node(i + 1));
  adj.forEach((nb, i) => { ns[i].neighbors = nb.map((x) => ns[x - 1]); });
  ns.forEach((n) => __GIN.add(n)); return ns[0];
}
function __serg(n) {
  if (!n) return [];
  const seen = new Set([n]), q = [n];
  for (let i = 0; i < q.length && q.length < 100000; i++) for (const m of q[i].neighbors) if (!seen.has(m)) { seen.add(m); q.push(m); }
  for (const m of seen) if (__GIN.has(m)) return 'not a deep copy: the returned graph reuses nodes from the input';
  q.sort((a, b) => a.val - b.val);
  return q.map((c) => c.neighbors.map((m) => m.val));
}
'''


class JavaScript(Lang):
    id, name, ext, tools = "javascript", "JavaScript (Node)", "js", ("node",)
    DOC = {"int": "number", "long": "number", "double": "number", "bool": "boolean", "string": "string", "char": "character"}

    def doc(self, t):
        if t[0] == "prim":
            return self.DOC[t[1]]
        if t[0] in ("arr", "list"):
            return self.doc(t[1]) + "[]"
        return t[1]

    def lit(self, t, v):
        if t[0] == "prim":
            if t[1] == "double":
                return fmt_double(v)
            if t[1] in ("string", "char"):
                return _esc(v, '"', lambda o: "\\u%04x" % o)
            if t[1] == "bool":
                return "true" if v else "false"
            return str(v)
        if t[0] in ("arr", "list"):
            return "[" + ", ".join(self.lit(t[1], x) for x in v) + "]"
        if t[1] == "Node":
            return "__mkg(%s)" % json.dumps(v)
        inner = "[" + ", ".join("null" if x is None else str(x) for x in v) + "]"
        return ("__mkl(%s)" if t[1] == "ListNode" else "__mkt(%s)") % inner

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += ("/**\n * Definition for singly-linked list.\n * function ListNode(val, next) {\n"
                  " *     this.val = (val===undefined ? 0 : val)\n *     this.next = (next===undefined ? null : next)\n * }\n */\n")
        if _uses(fn, "TreeNode"):
            s += ("/**\n * Definition for a binary tree node.\n * function TreeNode(val, left, right) {\n"
                  " *     this.val = (val===undefined ? 0 : val)\n *     this.left = (left===undefined ? null : left)\n"
                  " *     this.right = (right===undefined ? null : right)\n * }\n */\n")
        if _uses(fn, "Node"):
            s += ("/**\n * // Definition for a _Node.\n * function _Node(val, neighbors) {\n"
                  " *    this.val = val === undefined ? 0 : val;\n"
                  " *    this.neighbors = neighbors === undefined ? [] : neighbors;\n * };\n */\n")
        return s

    def _doc(self, params, ret, extra=""):
        doc = "/**\n" + extra + "".join(" * @param {%s} %s\n" % (self.doc(p.t).replace("Node", "_Node") if p.t == ("node", "Node") else self.doc(p.t), p.name)
                                  for p in params if p.passed)
        if ret[0] == "void":
            return doc + " * @return {void}\n */\n"
        r = "_Node" if ret == ("node", "Node") else self.doc(ret)
        return doc + " * @return {%s}\n */\n" % r

    def starter(self, fn):
        if fn.roundtrip:
            out = ""
            for m in fn.roundtrip:
                out += self._doc(m.params, m.ret) + "var %s = function(%s) {\n    \n};\n\n" % (m.name, ", ".join(p.name for p in m.params))
            expr = ", ".join(p.name for p in fn.P)
            for m in fn.roundtrip:
                expr = "%s(%s)" % (m.name, expr)
            return out + "/**\n * Your functions will be called as such:\n * %s;\n */\n" % expr
        if fn.design:
            out = self.node_comment(fn) + self._doc(fn.ctor.params, ("void",)).replace(" * @return {void}\n", "")
            out = out.replace("/**\n */\n", "")
            out += "var %s = function(%s) {\n    \n};\n" % (fn.cls, ", ".join(p.name for p in fn.ctor.params))
            for m in fn.mlist:
                out += "\n" + self._doc(m.params, m.ret) + "%s.prototype.%s = function(%s) {\n    \n};\n" % (
                    fn.cls, m.name, ", ".join(p.name for p in m.params))
            return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * var obj = new %s(%s)\n */\n" % (
                fn.cls, fn.cls, ", ".join(p.name for p in fn.ctor.params))
        doc = self._doc(fn.P, fn.ret)
        if fn.out_arg is not None:
            doc = doc.replace(" * @return {void}\n", " * @return {void} Do not return anything, modify %s in-place instead.\n" % fn.params[fn.out_arg][0])
        return self.node_comment(fn) + doc + "var %s = function(%s) {\n    \n};\n" % (fn.name, ", ".join(p.name for p in fn.P if p.passed))

    def setup_call(self, fn, args):
        if fn.is_ops:
            return json.dumps(args), "__ops(%s, __a[0], __a[1], %s)" % (fn.cls, json.dumps(_void_methods(fn))), "__r"
        lits = "[" + ", ".join(self.lit(p.value_type, v) for p, v in zip(fn.P, args)) + "]"
        if fn.roundtrip:
            names = [m.name for m in fn.roundtrip]
            must = "true" if fn.roundtrip[0].ret == ("prim", "string") else "false"
            return lits, "__rt([%s], %s, ...__a, %s)" % (", ".join(names), json.dumps(names), must), "__conv(__r)"
        if fn.has_roles:
            lits = "__prep(%s, %s, %s)" % (lits, json.dumps(_roles(fn)), json.dumps([k for k, _ in fn.call_params]))
        rt = fn.result_type
        ser = {("node", "ListNode"): "__serl(__r)", ("node", "TreeNode"): "__sert(__r)",
               ("node", "Node"): "__serg(__r)"}.get(rt, "__conv(__r)")
        return lits, "%s(...__a)" % fn.name, ser

    def extra(self, fn):
        return JS_EXTRA + (JS_GRAPH if _uses(fn, "Node") else "")

    def prelude(self, fn):
        return JS_PRELUDE + (JS_NODE if _uses(fn, "Node") else "")

    def build(self, fn, code, cases):
        lines, call, ser = [], "null", "null"
        for args in cases:
            a, call, ser = self.setup_call(fn, args)
            lines.append("  () => %s," % a)
        op = _out_pos(fn)
        outarg = "    __r = __a[%d];\n" % op if op is not None else ""
        code = code.rstrip() + "\n"
        harness = (JS_HARNESS.replace("%CASES%", "\n".join(lines)).replace("%CALL%", call)
                   .replace("%SER%", "JSON.stringify(%s)" % ser).replace("%OUTARG%", outarg).replace("%EXTRA%", self.extra(fn)))
        pre = self.prelude(fn)
        fix = line_fixer(r"main\.js:(\d+)", "solution.js", _count_lines(pre), _count_lines(code))
        return Program({"main.js": pre + code + harness}, ["node", "--stack-size=65500", "main.js"], fixer=fix)


# =================================================================== Java

JAVA_IMPORTS = ["import java.util.*;", "import java.util.function.*;", "import java.util.stream.*;",
                "import java.math.*;", "import java.io.*;"]

JAVA_HELPERS = r'''
class __H {
    static String q(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '"') b.append("\\\""); else if (c == '\\') b.append("\\\\");
            else if (c == '\n') b.append("\\n"); else if (c == '\r') b.append("\\r"); else if (c == '\t') b.append("\\t");
            else if (c < 0x20) b.append(String.format("\\u%04x", (int) c)); else b.append(c);
        }
        return b.append('"').toString();
    }
    static String s(Object o) {
        if (o == null) return "null";
        if (o instanceof Integer || o instanceof Long || o instanceof Short || o instanceof Byte) return o.toString();
        if (o instanceof Double || o instanceof Float) return Double.toString(((Number) o).doubleValue());
        if (o instanceof Boolean) return o.toString();
        if (o instanceof String) return q((String) o);
        if (o instanceof Character) return q(String.valueOf(o));
        if (o instanceof ListNode) return sl((ListNode) o);
        if (o instanceof TreeNode) return st((TreeNode) o);
        StringBuilder b = new StringBuilder("[");
        if (o instanceof int[]) { int[] a = (int[]) o; for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(a[i]); } }
        else if (o instanceof long[]) { long[] a = (long[]) o; for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(a[i]); } }
        else if (o instanceof double[]) { double[] a = (double[]) o; for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(Double.toString(a[i])); } }
        else if (o instanceof boolean[]) { boolean[] a = (boolean[]) o; for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(a[i]); } }
        else if (o instanceof char[]) { char[] a = (char[]) o; for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(q(String.valueOf(a[i]))); } }
        else if (o instanceof Object[]) { Object[] a = (Object[]) o; for (int i = 0; i < a.length; i++) { if (i > 0) b.append(','); b.append(s(a[i])); } }
        else if (o instanceof Iterable) { boolean f = true; for (Object x : (Iterable<?>) o) { if (!f) b.append(','); f = false; b.append(s(x)); } }
        else return q(o.toString());
        return b.append(']').toString();
    }
    @SafeVarargs static <T> List<T> L(T... xs) { return new ArrayList<>(Arrays.asList(xs)); }
    static void cyc(ListNode h, int pos) {
        if (pos < 0 || h == null) return;
        ArrayList<ListNode> ns = new ArrayList<>(); while (h != null) { ns.add(h); h = h.next; }
        ns.get(ns.size() - 1).next = ns.get(pos);
    }
    static TreeNode find(TreeNode r, int v) {
        ArrayDeque<TreeNode> st = new ArrayDeque<>(); if (r != null) st.push(r);
        while (!st.isEmpty()) { TreeNode n = st.pop(); if (n.val == v) return n; if (n.left != null) st.push(n.left); if (n.right != null) st.push(n.right); }
        throw new IllegalArgumentException("no node with value " + v + " in the tree");
    }
    static ListNode mkl(int[] a) { ListNode h = null; for (int i = a.length - 1; i >= 0; i--) h = new ListNode(a[i], h); return h; }
    static TreeNode mkt(Integer[] a) {
        if (a.length == 0) return null;
        TreeNode root = new TreeNode(a[0]); ArrayList<TreeNode> q = new ArrayList<>(); q.add(root); int i = 1, qi = 0;
        while (i < a.length && qi < q.size()) {
            TreeNode n = q.get(qi++);
            if (i < a.length && a[i] != null) { n.left = new TreeNode(a[i]); q.add(n.left); } i++;
            if (i < a.length && a[i] != null) { n.right = new TreeNode(a[i]); q.add(n.right); } i++;
        }
        return root;
    }
    static String sl(ListNode n) {
        StringBuilder b = new StringBuilder("["); int k = 0;
        while (n != null && k < 100000) { if (k++ > 0) b.append(','); b.append(n.val); n = n.next; }
        return b.append(']').toString();
    }
    static String st(TreeNode n) {
        if (n == null) return "[]";
        ArrayList<TreeNode> q = new ArrayList<>(); q.add(n); ArrayList<String> o = new ArrayList<>(); int i = 0;
        while (i < q.size() && q.size() < 400000) { TreeNode c = q.get(i++); if (c == null) { o.add("null"); continue; } o.add(Integer.toString(c.val)); q.add(c.left); q.add(c.right); }
        while (!o.isEmpty() && o.get(o.size() - 1).equals("null")) o.remove(o.size() - 1);
        return "[" + String.join(",", o) + "]";
    }
    static final class P {
        final String s; int i = 0;
        P(String s) { this.s = s; }
        void ws() { while (i < s.length() && " ,\n\r\t".indexOf(s.charAt(i)) >= 0) i++; }
        Object v() {
            ws(); char c = s.charAt(i);
            if (c == '[') { i++; ArrayList<Object> a = new ArrayList<>(); ws(); while (s.charAt(i) != ']') { a.add(v()); ws(); } i++; return a; }
            if (c == '"') {
                i++; StringBuilder b = new StringBuilder();
                while (s.charAt(i) != '"') {
                    char d = s.charAt(i++);
                    if (d != '\\') { b.append(d); continue; }
                    char e = s.charAt(i++);
                    if (e == 'n') b.append('\n'); else if (e == 't') b.append('\t'); else if (e == 'r') b.append('\r');
                    else if (e == 'b') b.append('\b'); else if (e == 'f') b.append('\f');
                    else if (e == 'u') { b.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); i += 4; }
                    else b.append(e);
                }
                i++; return b.toString();
            }
            if (c == 't') { i += 4; return Boolean.TRUE; }
            if (c == 'f') { i += 5; return Boolean.FALSE; }
            if (c == 'n') { i += 4; return null; }
            int st = i; while (i < s.length() && "+-0123456789.eE".indexOf(s.charAt(i)) >= 0) i++;
            String num = s.substring(st, i);
            if (num.contains(".") || num.contains("e") || num.contains("E")) return Double.parseDouble(num);
            return Long.parseLong(num);
        }
    }
    static List<?> input() {
        try { return (List<?>) new P(new String(java.nio.file.Files.readAllBytes(java.nio.file.Paths.get("input.json")), "UTF-8")).v(); }
        catch (Exception e) { throw new RuntimeException(e); }
    }
    static String trace(Throwable e) {
        StringWriter sw = new StringWriter(); e.printStackTrace(new PrintWriter(sw));
        StringBuilder b = new StringBuilder(); int k = 0;
        for (String line : sw.toString().split("\n")) {
            if (line.contains("at Main.") || line.contains("jdk.internal") || line.contains("java.base/java.lang.reflect")) continue;
            if (k++ > 14) { b.append("\t...\n"); break; }
            b.append(line).append('\n');
        }
        return b.toString();
    }
}
class ListNode { int val; ListNode next; ListNode() {} ListNode(int val) { this.val = val; } ListNode(int val, ListNode next) { this.val = val; this.next = next; } }
class TreeNode { int val; TreeNode left; TreeNode right; TreeNode() {} TreeNode(int val) { this.val = val; } TreeNode(int val, TreeNode left, TreeNode right) { this.val = val; this.left = left; this.right = right; } }
'''

JAVA_GRAPH = r'''
class Node {
    public int val;
    public List<Node> neighbors;
    public Node() { val = 0; neighbors = new ArrayList<Node>(); }
    public Node(int _val) { val = _val; neighbors = new ArrayList<Node>(); }
    public Node(int _val, ArrayList<Node> _neighbors) { val = _val; neighbors = _neighbors; }
}
class __G {
    static Set<Node> IN = Collections.newSetFromMap(new IdentityHashMap<>());
    static Node mk(int[][] adj) {
        if (adj.length == 0) return null;
        Node[] ns = new Node[adj.length];
        for (int i = 0; i < adj.length; i++) ns[i] = new Node(i + 1);
        for (int i = 0; i < adj.length; i++) for (int x : adj[i]) ns[i].neighbors.add(ns[x - 1]);
        IN.addAll(Arrays.asList(ns));
        return ns[0];
    }
    static String s(Node n) {
        if (n == null) return "[]";
        Set<Node> seen = Collections.newSetFromMap(new IdentityHashMap<>()); ArrayList<Node> q = new ArrayList<>(); q.add(n); seen.add(n);
        for (int i = 0; i < q.size() && q.size() < 100000; i++) for (Node m : q.get(i).neighbors) if (m != null && seen.add(m)) q.add(m);
        for (Node m : q) if (IN.contains(m)) return __H.q("not a deep copy: the returned graph reuses nodes from the input");
        q.sort((a, b) -> Integer.compare(a.val, b.val));
        StringBuilder b = new StringBuilder("[");
        for (int i = 0; i < q.size(); i++) {
            if (i > 0) b.append(',');
            b.append('['); List<Node> nb = q.get(i).neighbors;
            for (int k = 0; k < nb.size(); k++) { if (k > 0) b.append(','); b.append(nb.get(k) == null ? "null" : Integer.toString(nb.get(k).val)); }
            b.append(']');
        }
        return b.append(']').toString();
    }
}
'''


def _hoist(code, pattern):
    """Pull matching lines (imports) out of user code, leaving blank lines so line numbers survive."""
    rx = re.compile(pattern)
    found, out = [], []
    for line in code.split("\n"):
        if rx.match(line):
            found.append(line.strip())
            out.append("")
        else:
            out.append(line)
    return "\n".join(out), found


def _dedupe(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


class Java(Lang):
    id, name, ext, tools = "java", "Java", "java", ("javac", "java")
    PRIM = {"int": "int", "long": "long", "double": "double", "bool": "boolean", "string": "String", "char": "char"}
    BOX = {"int": "Integer", "long": "Long", "double": "Double", "bool": "Boolean", "string": "String", "char": "Character"}

    def tname(self, t, boxed=False):
        if t[0] == "prim":
            return (self.BOX if boxed else self.PRIM)[t[1]]
        if t[0] == "arr":
            return self.tname(t[1]) + "[]"
        if t[0] == "list":
            return "List<%s>" % self.tname(t[1], boxed=True)
        return t[1]

    def lit(self, t, v):
        if t[0] == "prim":
            p = t[1]
            if p == "int":
                return "(-2147483647-1)" if v == INT_MIN else str(v)
            if p == "long":
                return "(-9223372036854775807L-1L)" if v == LONG_MIN else "%dL" % v
            if p == "double":
                return fmt_double(v)
            if p == "bool":
                return "true" if v else "false"
            if p == "string":
                return _esc(v, '"', lambda o: "\\u%04x" % o)
            return _esc(v, "'", lambda o: "\\u%04x" % o)
        if t[0] == "arr":
            return "new %s{%s}" % (self.tname(t), ", ".join(self.lit(t[1], x) for x in v))
        if t[0] == "list":
            return "__H.L(%s)" % ", ".join(self.lit(t[1], x) for x in v)
        if t[1] == "ListNode":
            return "__H.mkl(new int[]{%s})" % ", ".join(str(x) for x in v)
        return "__H.mkt(new Integer[]{%s})" % ", ".join("null" if x is None else str(x) for x in v)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += ("/**\n * Definition for singly-linked list.\n * public class ListNode {\n *     int val;\n *     ListNode next;\n"
                  " *     ListNode() {}\n *     ListNode(int val) { this.val = val; }\n"
                  " *     ListNode(int val, ListNode next) { this.val = val; this.next = next; }\n * }\n */\n")
        if _uses(fn, "TreeNode"):
            s += ("/**\n * Definition for a binary tree node.\n * public class TreeNode {\n *     int val;\n *     TreeNode left;\n"
                  " *     TreeNode right;\n *     TreeNode() {}\n *     TreeNode(int val) { this.val = val; }\n"
                  " *     TreeNode(int val, TreeNode left, TreeNode right) {\n *         this.val = val;\n"
                  " *         this.left = left;\n *         this.right = right;\n *     }\n * }\n */\n")
        if _uses(fn, "Node"):
            s += ("/*\n// Definition for a Node.\nclass Node {\n    public int val;\n    public List<Node> neighbors;\n"
                  "    public Node() {\n        val = 0;\n        neighbors = new ArrayList<Node>();\n    }\n"
                  "    public Node(int _val) {\n        val = _val;\n        neighbors = new ArrayList<Node>();\n    }\n"
                  "    public Node(int _val, ArrayList<Node> _neighbors) {\n        val = _val;\n        neighbors = _neighbors;\n    }\n}\n*/\n\n")
        return s

    def _ps(self, params):
        return ", ".join("%s %s" % (self.tname(p.t), p.name) for p in params if p.passed)

    def starter(self, fn):
        if fn.design:
            out = self.node_comment(fn) + "class %s {\n" % fn.cls
            if fn.roundtrip is None:
                out += "\n    public %s(%s) {\n        \n    }\n" % (fn.cls, self._ps(fn.ctor.params))
            for m in fn.mlist:
                out += "\n    public %s %s(%s) {\n        \n    }\n" % ("void" if m.ret[0] == "void" else self.tname(m.ret), m.name, self._ps(m.params))
            out += "}\n"
            if fn.roundtrip:
                expr = ", ".join(p.name for p in fn.P)
                for m in fn.roundtrip:
                    expr = "%s.%s(%s)" % (fn.cls.lower(), m.name, expr)
                return out + "\n// Your %s object will be instantiated and called as such:\n// %s %s = new %s();\n// %s;\n" % (
                    fn.cls, fn.cls, fn.cls.lower(), fn.cls, expr)
            return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * %s obj = new %s(%s);\n */\n" % (
                fn.cls, fn.cls, fn.cls, ", ".join(p.name for p in fn.ctor.params))
        ret = "void" if fn.out_arg is not None else self.tname(fn.ret)
        return self.node_comment(fn) + "class Solution {\n    public %s %s(%s) {\n        \n    }\n}\n" % (ret, fn.name, self._ps(fn.P))

    def conv(self, t, defs):
        """Generate (once per type) a static method converting parsed JSON (Object) into type t."""
        key = repr(t)
        if key in defs:
            return defs[key][0]
        name = "__c%d" % len(defs)
        defs[key] = (name, None)
        J = self.tname(t)
        if t[0] == "prim":
            body = {"int": "return ((Number) o).intValue();", "long": "return ((Number) o).longValue();",
                    "double": "return ((Number) o).doubleValue();", "bool": "return (Boolean) o;",
                    "string": "return (String) o;", "char": "return ((String) o).charAt(0);"}[t[1]]
        elif t[0] == "arr":
            inner = self.conv(t[1], defs)
            create = "new " + J.replace("[]", "[l.size()]", 1)
            body = "List<?> l = (List<?>) o; %s r = %s; for (int i = 0; i < l.size(); i++) r[i] = %s(l.get(i)); return r;" % (J, create, inner)
        elif t[0] == "list":
            inner = self.conv(t[1], defs)
            body = "List<?> l = (List<?>) o; %s r = new ArrayList<>(); for (Object x : l) r.add(%s(x)); return r;" % (J, inner)
        elif t[1] == "ListNode":
            body = ("List<?> l = (List<?>) o; int[] a = new int[l.size()]; for (int i = 0; i < a.length; i++) "
                    "a[i] = ((Number) l.get(i)).intValue(); return __H.mkl(a);")
        elif t[1] == "Node":
            body = ("List<?> l = (List<?>) o; int[][] a = new int[l.size()][]; for (int i = 0; i < a.length; i++) { "
                    "List<?> r = (List<?>) l.get(i); a[i] = new int[r.size()]; for (int k = 0; k < a[i].length; k++) "
                    "a[i][k] = ((Number) r.get(k)).intValue(); } return __G.mk(a);")
        else:
            body = ("List<?> l = (List<?>) o; Integer[] a = new Integer[l.size()]; for (int i = 0; i < a.length; i++) "
                    "a[i] = l.get(i) == null ? null : ((Number) l.get(i)).intValue(); return __H.mkt(a);")
        defs[key] = (name, "    static %s %s(Object o) { %s }\n" % (J, name, body))
        return name

    def ser(self, t, expr):
        return {("node", "ListNode"): "__H.sl(%s)", ("node", "TreeNode"): "__H.st(%s)",
                ("node", "Node"): "__G.s(%s)"}.get(t, "__H.s(%s)") % expr

    def _test(self, i, body):
        return ("    static void __t%d() {\n" % i +
                '        System.out.print("\\u001eBEGIN %d\\n"); System.out.flush();\n' % i +
                "        try {\n" + body +
                '        System.out.print("\\u001eEND %d " + String.format(Locale.ROOT, "%%.3f", __ms) + " " + __out + "\\n");\n' % i +
                "        } catch (Throwable __e) {\n" +
                '            System.out.print("\\u001eERR %d " + __H.q(__H.trace(__e)) + "\\n");\n' % i +
                "        }\n        System.out.flush();\n    }\n")

    def _ops_body(self, fn, args):
        ops, al = args
        b = ["        long __s = System.nanoTime();\n", '        StringBuilder __b = new StringBuilder("[null");\n',
             "        %s __o = new %s(%s);\n" % (fn.cls, fn.cls, ", ".join(self.lit(p.t, v) for p, v in zip(fn.ctor.params, al[0])))]
        for op, a in zip(ops[1:], al[1:]):
            m = fn.methods[op]
            call = "__o.%s(%s)" % (op, ", ".join(self.lit(p.t, v) for p, v in zip(m.params, a)))
            if m.ret[0] == "void":
                b.append('        %s; __b.append(",null");\n' % call)
            else:
                b.append("        __b.append(',').append(%s);\n" % self.ser(m.ret, call))
        b.append("        String __out = __b.append(']').toString();\n        double __ms = (System.nanoTime() - __s) / 1e6;\n")
        return "".join(b)

    def build(self, fn, code, cases):
        code, imports = _hoist(code, r"^\s*import\s+(static\s+)?[\w.*]+\s*;\s*$")
        code, _ = _hoist(code, r"^\s*package\s+[\w.]+\s*;\s*$")
        code = re.sub(r"\bpublic(\s+final)?\s+class\s+(?=\w)", "class ", code).rstrip() + "\n"
        defs = {}
        tests = []
        rt = fn.result_type
        if not fn.is_ops:
            convs = [self.conv(p.value_type, defs) for p in fn.P]
        for i in range(len(cases)):
            if fn.is_ops:
                tests.append(self._test(i, self._ops_body(fn, cases[i])))
                continue
            decls, after = "", ""
            for k, p in enumerate(fn.P):
                if p.role == "nodeIn":
                    decls += "        TreeNode a%d = __H.find(a%d, %s(__a.get(%d)));\n" % (k, p.target_idx, convs[k], k)
                else:
                    decls += "        %s a%d = %s(__a.get(%d));\n" % (self.tname(p.value_type), k, convs[k], k)
                if p.role == "cycle":
                    after += "        __H.cyc(a%d, a%d);\n" % (p.target_idx, k)
            argl = ", ".join("a%d" % k for k, _ in fn.call_params)
            if fn.roundtrip:
                call = argl
                for m in fn.roundtrip:
                    call = "new %s().%s(%s)" % (fn.cls, m.name, call)
            else:
                call = "new Solution().%s(%s)" % (fn.name, argl)
            if fn.out_arg is not None:
                call = "        %s;\n        %s __r = a%d;\n" % (call, self.tname(rt), fn.out_arg)
            else:
                call = "        %s __r = %s;\n" % (self.tname(rt), call)
            tests.append(self._test(i, "        List<?> __a = (List<?>) IN.get(%d);\n" % i + decls + after +
                                    "        long __s = System.nanoTime();\n" + call +
                                    "        double __ms = (System.nanoTime() - __s) / 1e6;\n" +
                                    "        String __out = %s;\n" % self.ser(rt, "__r")))
        main = ("public class Main {\n    static List<?> IN;\n    public static void main(String[] args) {\n        IN = __H.input();\n" +
                "".join("        __t%d();\n" % i for i in range(len(cases))) + "    }\n" +
                "".join(d for _, d in defs.values()) + "".join(tests) + "}\n")
        head = "\n".join(_dedupe(JAVA_IMPORTS + imports)) + "\n" + main + JAVA_HELPERS + (JAVA_GRAPH if _uses(fn, "Node") else "")
        fix = line_fixer(r"Main\.java:(\d+)", "Solution.java", _count_lines(head), _count_lines(code))
        return Program({"Main.java": head + code, "input.json": json.dumps(cases)},
                       ["java", "-Xss256m", "-XX:+UseSerialGC", "-cp", ".", "Main"],
                       compile=["javac", "-encoding", "UTF-8", "-nowarn", "-d", ".", "Main.java"], fixer=fix)


# ================================================================= Kotlin

KT_IMPORTS = ["import java.util.PriorityQueue", "import java.util.TreeMap", "import java.util.TreeSet",
              "import java.util.LinkedList", "import java.util.Stack", "import java.util.Queue",
              "import java.util.Deque", "import kotlin.math.*"]

KT_NODES = '''class ListNode(var `val`: Int) { var next: ListNode? = null }
class TreeNode(var `val`: Int) { var left: TreeNode? = null; var right: TreeNode? = null }
'''

KT_HARNESS = r'''
object __H {
    fun q(s: String): String {
        val b = StringBuilder("\"")
        for (c in s) {
            when {
                c == '"' -> b.append("\\\"")
                c == '\\' -> b.append("\\\\")
                c == '\n' -> b.append("\\n")
                c == '\r' -> b.append("\\r")
                c == '\t' -> b.append("\\t")
                c.code < 0x20 -> b.append(String.format("\\u%04x", c.code))
                else -> b.append(c)
            }
        }
        return b.append('"').toString()
    }
    fun s(o: Any?): String = when (o) {
        null -> "null"
        is Int, is Long, is Short, is Byte -> o.toString()
        is Double -> o.toString()
        is Float -> o.toDouble().toString()
        is Boolean -> o.toString()
        is String -> q(o)
        is Char -> q(o.toString())
        is ListNode -> sl(o)
        is TreeNode -> st(o)
        is IntArray -> o.joinToString(",", "[", "]")
        is LongArray -> o.joinToString(",", "[", "]")
        is DoubleArray -> o.joinToString(",", "[", "]") { it.toString() }
        is BooleanArray -> o.joinToString(",", "[", "]")
        is CharArray -> o.joinToString(",", "[", "]") { q(it.toString()) }
        is Array<*> -> o.joinToString(",", "[", "]") { s(it) }
        is Iterable<*> -> o.joinToString(",", "[", "]") { s(it) }
        else -> q(o.toString())
    }
    fun cyc(h0: ListNode?, pos: Int) {
        if (pos < 0 || h0 == null) return
        val ns = ArrayList<ListNode>(); var h = h0
        while (h != null) { ns.add(h); h = h.next }
        ns[ns.size - 1].next = ns[pos]
    }
    fun find(r: TreeNode?, v: Int): TreeNode? {
        val st = ArrayList<TreeNode>(); if (r != null) st.add(r)
        while (st.isNotEmpty()) {
            val n = st.removeAt(st.size - 1)
            if (n.`val` == v) return n
            n.left?.let { st.add(it) }; n.right?.let { st.add(it) }
        }
        throw IllegalArgumentException("no node with value " + v + " in the tree")
    }
    fun mkl(a: IntArray): ListNode? {
        var h: ListNode? = null
        for (i in a.indices.reversed()) { val n = ListNode(a[i]); n.next = h; h = n }
        return h
    }
    fun mkt(a: Array<Int?>): TreeNode? {
        if (a.isEmpty() || a[0] == null) return null
        val root = TreeNode(a[0]!!); val q = ArrayList<TreeNode>(); q.add(root); var i = 1; var qi = 0
        while (i < a.size && qi < q.size) {
            val n = q[qi++]
            val l = a[i]; if (l != null) { val x = TreeNode(l); n.left = x; q.add(x) }; i++
            if (i < a.size) { val r = a[i]; if (r != null) { val x = TreeNode(r); n.right = x; q.add(x) } }; i++
        }
        return root
    }
    fun sl(n0: ListNode?): String {
        val o = ArrayList<String>(); var n = n0
        while (n != null && o.size < 100000) { o.add(n.`val`.toString()); n = n.next }
        return o.joinToString(",", "[", "]")
    }
    fun st(n: TreeNode?): String {
        if (n == null) return "[]"
        val q = ArrayList<TreeNode?>(); q.add(n); val o = ArrayList<String>(); var i = 0
        while (i < q.size && q.size < 400000) { val c = q[i++]; if (c == null) { o.add("null"); continue }; o.add(c.`val`.toString()); q.add(c.left); q.add(c.right) }
        while (o.isNotEmpty() && o[o.size - 1] == "null") o.removeAt(o.size - 1)
        return o.joinToString(",", "[", "]")
    }
    class P(val s: String) {
        var i = 0
        fun ws() { while (i < s.length && " ,\n\r\t".indexOf(s[i]) >= 0) i++ }
        fun v(): Any? {
            ws()
            val c = s[i]
            if (c == '[') { i++; val a = ArrayList<Any?>(); ws(); while (s[i] != ']') { a.add(v()); ws() }; i++; return a }
            if (c == '"') {
                i++
                val b = StringBuilder()
                while (s[i] != '"') {
                    val d = s[i++]
                    if (d != '\\') { b.append(d); continue }
                    val e = s[i++]
                    if (e == 'n') b.append('\n') else if (e == 't') b.append('\t') else if (e == 'r') b.append('\r')
                    else if (e == 'b') b.append('\b') else if (e == 'f') b.append('\u000c')
                    else if (e == 'u') { b.append(s.substring(i, i + 4).toInt(16).toChar()); i += 4 }
                    else b.append(e)
                }
                i++
                return b.toString()
            }
            if (c == 't') { i += 4; return true }
            if (c == 'f') { i += 5; return false }
            if (c == 'n') { i += 4; return null }
            val st = i
            while (i < s.length && "+-0123456789.eE".indexOf(s[i]) >= 0) i++
            val num = s.substring(st, i)
            return if (num.contains('.') || num.contains('e') || num.contains('E')) num.toDouble() else num.toLong()
        }
    }
    fun input(): List<*> = P(java.io.File("input.json").readText(Charsets.UTF_8)).v() as List<*>
    fun trace(e: Throwable): String {
        val sw = java.io.StringWriter(); e.printStackTrace(java.io.PrintWriter(sw))
        val b = StringBuilder(); var k = 0
        for (line in sw.toString().split("\n")) {
            if (line.contains("MainKt.__t") || line.contains("MainKt.main") || line.contains("jdk.internal")) continue
            if (k++ > 14) { b.append("\t...\n"); break }
            b.append(line).append('\n')
        }
        return b.toString()
    }
}
'''

KT_GRAPH = r'''
class Node(var `val`: Int) {
    var neighbors: ArrayList<Node?> = ArrayList<Node?>()
}
object __G {
    val IN: MutableSet<Node> = java.util.Collections.newSetFromMap(java.util.IdentityHashMap<Node, Boolean>())
    fun mk(adj: Array<IntArray>): Node? {
        if (adj.isEmpty()) return null
        val ns = Array(adj.size) { Node(it + 1) }
        for (i in adj.indices) for (x in adj[i]) ns[i].neighbors.add(ns[x - 1])
        IN.addAll(ns)
        return ns[0]
    }
    fun s(n: Node?): String {
        if (n == null) return "[]"
        val seen: MutableSet<Node> = java.util.Collections.newSetFromMap(java.util.IdentityHashMap<Node, Boolean>())
        val q = ArrayList<Node>(); q.add(n); seen.add(n)
        var i = 0
        while (i < q.size && q.size < 100000) { for (m in q[i].neighbors) if (m != null && seen.add(m)) q.add(m); i++ }
        for (m in q) if (IN.contains(m)) return __H.q("not a deep copy: the returned graph reuses nodes from the input")
        q.sortBy { it.`val` }
        return q.joinToString(",", "[", "]") { c -> c.neighbors.joinToString(",", "[", "]") { it?.`val`?.toString() ?: "null" } }
    }
}
'''


class Kotlin(Lang):
    id, name, ext, tools = "kotlin", "Kotlin", "kt", ("kotlinc", "java")
    PRIM = {"int": "Int", "long": "Long", "double": "Double", "bool": "Boolean", "string": "String", "char": "Char"}
    PRIM_ARR = {"int": "IntArray", "long": "LongArray", "double": "DoubleArray", "bool": "BooleanArray", "char": "CharArray"}
    PRIM_ARR_OF = {"int": "intArrayOf", "long": "longArrayOf", "double": "doubleArrayOf", "bool": "booleanArrayOf", "char": "charArrayOf"}

    def tname(self, t, nullable_node=True):
        if t[0] == "prim":
            return self.PRIM[t[1]]
        if t[0] == "arr":
            if t[1][0] == "prim" and t[1][1] in self.PRIM_ARR:
                return self.PRIM_ARR[t[1][1]]
            return "Array<%s>" % self.tname(t[1])
        if t[0] == "list":
            return "List<%s>" % self.tname(t[1])
        return t[1] + "?"

    def lit(self, t, v):
        if t[0] == "prim":
            p = t[1]
            if p == "int":
                return "(-2147483647-1)" if v == INT_MIN else str(v)
            if p == "long":
                return "(-9223372036854775807L-1L)" if v == LONG_MIN else "%dL" % v
            if p == "double":
                return fmt_double(v)
            if p == "bool":
                return "true" if v else "false"
            if p == "string":
                return _esc(v, '"', lambda o: "\\u%04x" % o, dollar=True)
            return _esc(v, "'", lambda o: "\\u%04x" % o)
        inner = ", ".join(self.lit(t[1], x) for x in v) if t[0] != "node" else None
        if t[0] == "arr":
            if t[1][0] == "prim" and t[1][1] in self.PRIM_ARR_OF:
                return "%s(%s)" % (self.PRIM_ARR_OF[t[1][1]], inner)
            return "arrayOf<%s>(%s)" % (self.tname(t[1]), inner)
        if t[0] == "list":
            return "mutableListOf<%s>(%s)" % (self.tname(t[1]), inner)
        if t[1] == "ListNode":
            return "__H.mkl(intArrayOf(%s))" % ", ".join(str(x) for x in v)
        return "__H.mkt(arrayOf<Int?>(%s))" % ", ".join("null" if x is None else str(x) for x in v)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += ("/**\n * Example:\n * var li = ListNode(5)\n * var v = li.`val`\n * Definition for singly-linked list.\n"
                  " * class ListNode(var `val`: Int) {\n *     var next: ListNode? = null\n * }\n */\n")
        if _uses(fn, "TreeNode"):
            s += ("/**\n * Example:\n * var ti = TreeNode(5)\n * var v = ti.`val`\n * Definition for a binary tree node.\n"
                  " * class TreeNode(var `val`: Int) {\n *     var left: TreeNode? = null\n *     var right: TreeNode? = null\n * }\n */\n")
        if _uses(fn, "Node"):
            s += ("/**\n * Definition for a Node.\n * class Node(var `val`: Int) {\n"
                  " *     var neighbors: ArrayList<Node?> = ArrayList<Node?>()\n * }\n */\n\n")
        return s

    def _ps(self, params):
        return ", ".join("%s: %s" % (p.name, self.tname(p.t)) for p in params if p.passed)

    def starter(self, fn):
        if fn.design:
            if fn.roundtrip:
                out = "class %s {\n" % fn.cls
            else:
                out = self.node_comment(fn) + "class %s(%s) {\n" % (fn.cls, self._ps(fn.ctor.params))
            for m in fn.mlist:
                ret = "" if m.ret[0] == "void" else ": " + self.tname(m.ret)
                out += "\n    fun %s(%s)%s {\n        \n    }\n" % (m.name, self._ps(m.params), ret)
            out += "}\n"
            if fn.roundtrip:
                expr = ", ".join(p.name for p in fn.P)
                for m in fn.roundtrip:
                    expr = "%s.%s(%s)" % (fn.cls.lower(), m.name, expr)
                return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * var %s = %s()\n * %s\n */\n" % (
                    fn.cls, fn.cls.lower(), fn.cls, expr)
            return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * var obj = %s(%s)\n */\n" % (
                fn.cls, fn.cls, ", ".join(p.name for p in fn.ctor.params))
        ret = "" if fn.out_arg is not None else ": " + self.tname(fn.ret)
        return self.node_comment(fn) + "class Solution {\n    fun %s(%s)%s {\n        \n    }\n}\n" % (fn.name, self._ps(fn.P), ret)

    def conv(self, t, defs):
        key = repr(t)
        if key in defs:
            return defs[key][0]
        name = "__c%d" % len(defs)
        defs[key] = (name, None)
        K = self.tname(t)
        if t[0] == "prim":
            body = {"int": "(o as Number).toInt()", "long": "(o as Number).toLong()", "double": "(o as Number).toDouble()",
                    "bool": "o as Boolean", "string": "o as String", "char": "(o as String)[0]"}[t[1]]
        elif t[0] == "arr":
            inner = self.conv(t[1], defs)
            body = "(o as List<*>).let { l -> %s(l.size) { %s(l[it]) } }" % (K, inner)
        elif t[0] == "list":
            inner = self.conv(t[1], defs)
            body = "(o as List<*>).map { %s(it) }.toMutableList()" % inner
        elif t[1] == "ListNode":
            body = "(o as List<*>).let { l -> __H.mkl(IntArray(l.size) { (l[it] as Number).toInt() }) }"
        elif t[1] == "Node":
            body = ("(o as List<*>).let { l -> __G.mk(Array(l.size) { i -> (l[i] as List<*>).let { r -> "
                    "IntArray(r.size) { (r[it] as Number).toInt() } } }) }")
        else:
            body = "(o as List<*>).let { l -> __H.mkt(Array<Int?>(l.size) { (l[it] as Number?)?.toInt() }) }"
        defs[key] = (name, "fun %s(o: Any?): %s = %s\n" % (name, K, body))
        return name

    def ser(self, t, expr):
        return {("node", "ListNode"): "__H.sl(%s)", ("node", "TreeNode"): "__H.st(%s)",
                ("node", "Node"): "__G.s(%s)"}.get(t, "__H.s(%s)") % expr

    def _test(self, i, body):
        return ("fun __t%d(__IN: List<*>) {\n" % i +
                '    print("\\u001eBEGIN %d\\n"); System.out.flush()\n' % i +
                "    try {\n" + body +
                '        print("\\u001eEND %d " + String.format(java.util.Locale.ROOT, "%%.3f", __ms) + " " + __out + "\\n")\n' % i +
                "    } catch (__e: Throwable) {\n" +
                '        print("\\u001eERR %d " + __H.q(__H.trace(__e)) + "\\n")\n' % i +
                "    }\n    System.out.flush()\n}\n")

    def _ops_body(self, fn, args):
        ops, al = args
        b = ["        val __s = System.nanoTime()\n", '        val __b = StringBuilder("[null")\n',
             "        val __o = %s(%s)\n" % (fn.cls, ", ".join(self.lit(p.t, v) for p, v in zip(fn.ctor.params, al[0])))]
        for op, a in zip(ops[1:], al[1:]):
            m = fn.methods[op]
            call = "__o.%s(%s)" % (op, ", ".join(self.lit(p.t, v) for p, v in zip(m.params, a)))
            if m.ret[0] == "void":
                b.append('        %s; __b.append(",null")\n' % call)
            else:
                b.append("        __b.append(',').append(%s)\n" % self.ser(m.ret, call))
        b.append("        val __out = __b.append(']').toString()\n        val __ms = (System.nanoTime() - __s) / 1e6\n")
        return "".join(b)

    def build(self, fn, code, cases):
        code, imports = _hoist(code, r"^\s*import\s+[\w.*`]+(\s+as\s+\w+)?\s*;?\s*$")
        code, _ = _hoist(code, r"^\s*package\s+[\w.]+\s*;?\s*$")
        code = code.rstrip() + "\n"
        rt = fn.result_type
        defs = {}
        tests = []
        if not fn.is_ops:
            convs = [self.conv(p.value_type, defs) for p in fn.P]
        for i in range(len(cases)):
            if fn.is_ops:
                tests.append(self._test(i, self._ops_body(fn, cases[i])))
                continue
            decls, after = "", ""
            for k, p in enumerate(fn.P):
                if p.role == "nodeIn":
                    decls += "        val a%d: TreeNode? = __H.find(a%d, %s(__a[%d]))\n" % (k, p.target_idx, convs[k], k)
                else:
                    decls += "        val a%d: %s = %s(__a[%d])\n" % (k, self.tname(p.value_type), convs[k], k)
                if p.role == "cycle":
                    after += "        __H.cyc(a%d, a%d)\n" % (p.target_idx, k)
            argl = ", ".join("a%d" % k for k, _ in fn.call_params)
            if fn.roundtrip:
                call = argl
                for m in fn.roundtrip:
                    call = "%s().%s(%s)" % (fn.cls, m.name, call)
            else:
                call = "Solution().%s(%s)" % (fn.name, argl)
            if fn.out_arg is not None:
                call = "        %s\n        val __r = a%d\n" % (call, fn.out_arg)
            else:
                call = "        val __r = %s\n" % call
            tests.append(self._test(i, "        val __a = __IN[%d] as List<*>\n" % i + decls + after +
                                    "        val __s = System.nanoTime()\n" + call +
                                    "        val __ms = (System.nanoTime() - __s) / 1e6\n" +
                                    "        val __out = %s\n" % self.ser(rt, "__r")))
        main = "fun main() {\n    val __IN = __H.input()\n" + "".join("    __t%d(__IN)\n" % i for i in range(len(cases))) + "}\n"
        head = "\n".join(_dedupe(KT_IMPORTS + imports)) + "\n" + KT_NODES
        graph = KT_GRAPH if _uses(fn, "Node") else ""
        fix = line_fixer(r"main\.kt:(\d+)", "Solution.kt", _count_lines(head), _count_lines(code))
        return Program({"main.kt": head + code + KT_HARNESS + graph + "".join(d for _, d in defs.values()) + "".join(tests) + main,
                        "input.json": json.dumps(cases)},
                       ["java", "-Xss256m", "-XX:+UseSerialGC", "-jar", "main.jar"],
                       compile=["kotlinc", "main.kt", "-include-runtime", "-nowarn", "-d", "main.jar"], fixer=fix)


# ==================================================================== C++

CPP_PRELUDE = r'''#include <bits/stdc++.h>
using namespace std;
struct ListNode { int val; ListNode *next; ListNode() : val(0), next(nullptr) {} ListNode(int x) : val(x), next(nullptr) {} ListNode(int x, ListNode *next) : val(x), next(next) {} };
struct TreeNode { int val; TreeNode *left; TreeNode *right; TreeNode() : val(0), left(nullptr), right(nullptr) {} TreeNode(int x) : val(x), left(nullptr), right(nullptr) {} TreeNode(int x, TreeNode *left, TreeNode *right) : val(x), left(left), right(right) {} };
#line 1 "solution.cpp"
'''

CPP_HARNESS = r'''
#line 1 "harness.cpp"
static const long long __NUL = LLONG_MIN;
static string __q(const string& s) {
    string o = "\"";
    for (unsigned char c : s) {
        if (c == '"') o += "\\\""; else if (c == '\\') o += "\\\\";
        else if (c == '\n') o += "\\n"; else if (c == '\r') o += "\\r"; else if (c == '\t') o += "\\t";
        else if (c < 0x20) { char b[8]; snprintf(b, 8, "\\u%04x", c); o += b; }
        else o += (char)c;
    }
    return o + "\"";
}
static string __j(int x) { return to_string(x); }
static string __j(long x) { return to_string(x); }
static string __j(long long x) { return to_string(x); }
static string __j(unsigned x) { return to_string(x); }
static string __j(unsigned long x) { return to_string(x); }
static string __j(unsigned long long x) { return to_string(x); }
static string __j(double x) { char b[64]; snprintf(b, 64, "%.17g", x); return b; }
static string __j(float x) { return __j((double)x); }
static string __j(bool x) { return x ? "true" : "false"; }
static string __j(char x) { return __q(string(1, x)); }
static string __j(const string& s) { return __q(s); }
static string __j(const char* s) { return __q(s); }
static string __j(ListNode* n) {
    string o = "["; int k = 0;
    while (n && k < 100000) { if (k++) o += ","; o += to_string(n->val); n = n->next; }
    return o + "]";
}
static string __j(TreeNode* n) {
    if (!n) return "[]";
    vector<TreeNode*> q{n}; vector<string> o; size_t i = 0;
    while (i < q.size() && q.size() < 400000) { TreeNode* c = q[i++]; if (!c) { o.push_back("null"); continue; } o.push_back(to_string(c->val)); q.push_back(c->left); q.push_back(c->right); }
    while (!o.empty() && o.back() == "null") o.pop_back();
    string r = "["; for (size_t k = 0; k < o.size(); k++) { if (k) r += ","; r += o[k]; } return r + "]";
}
template <class T> static string __j(const vector<T>& v) {
    string o = "[";
    for (size_t i = 0; i < v.size(); i++) { if (i) o += ","; o += __j(static_cast<T>(v[i])); }
    return o + "]";
}
static ListNode* __mkl(const vector<int>& a) { ListNode* h = nullptr; for (int i = (int)a.size() - 1; i >= 0; i--) h = new ListNode(a[i], h); return h; }
static TreeNode* __mkt(const vector<long long>& a) {
    if (a.empty() || a[0] == __NUL) return nullptr;
    TreeNode* root = new TreeNode((int)a[0]); vector<TreeNode*> q{root}; size_t i = 1, qi = 0;
    while (i < a.size() && qi < q.size()) {
        TreeNode* n = q[qi++];
        if (i < a.size() && a[i] != __NUL) { n->left = new TreeNode((int)a[i]); q.push_back(n->left); } i++;
        if (i < a.size() && a[i] != __NUL) { n->right = new TreeNode((int)a[i]); q.push_back(n->right); } i++;
    }
    return root;
}
static void __cyc(ListNode* h, int pos) {
    if (pos < 0 || !h) return;
    vector<ListNode*> ns; while (h) { ns.push_back(h); h = h->next; }
    ns.back()->next = ns[pos];
}
static TreeNode* __find(TreeNode* r, int v) {
    vector<TreeNode*> st; if (r) st.push_back(r);
    while (!st.empty()) { TreeNode* n = st.back(); st.pop_back(); if (n->val == v) return n; if (n->left) st.push_back(n->left); if (n->right) st.push_back(n->right); }
    throw invalid_argument("no node with value " + to_string(v) + " in the tree");
}
%GRAPH%
static string __ms(chrono::steady_clock::time_point s) {
    double ms = chrono::duration<double, milli>(chrono::steady_clock::now() - s).count();
    char b[32]; snprintf(b, 32, "%.3f", ms); return b;
}
int main() {
%TESTS%
    return 0;
}
'''

CPP_NODE = r'''class Node {
public:
    int val;
    vector<Node*> neighbors;
    Node() { val = 0; neighbors = vector<Node*>(); }
    Node(int _val) { val = _val; neighbors = vector<Node*>(); }
    Node(int _val, vector<Node*> _neighbors) { val = _val; neighbors = _neighbors; }
};
'''

CPP_GRAPH = r'''
static unordered_set<Node*> __GIN;
static Node* __mkg(const vector<vector<int>>& adj) {
    if (adj.empty()) return nullptr;
    vector<Node*> ns; for (size_t i = 0; i < adj.size(); i++) ns.push_back(new Node((int)i + 1));
    for (size_t i = 0; i < adj.size(); i++) for (int x : adj[i]) ns[i]->neighbors.push_back(ns[x - 1]);
    for (Node* n : ns) __GIN.insert(n);
    return ns[0];
}
static string __j(Node* n) {
    if (!n) return "[]";
    unordered_set<Node*> seen{n}; vector<Node*> q{n};
    for (size_t i = 0; i < q.size() && q.size() < 100000; i++) for (Node* m : q[i]->neighbors) if (m && seen.insert(m).second) q.push_back(m);
    for (Node* m : q) if (__GIN.count(m)) return __q("not a deep copy: the returned graph reuses nodes from the input");
    sort(q.begin(), q.end(), [](Node* a, Node* b) { return a->val < b->val; });
    string o = "[";
    for (size_t i = 0; i < q.size(); i++) {
        if (i) o += ",";
        o += "[";
        for (size_t k = 0; k < q[i]->neighbors.size(); k++) { if (k) o += ","; o += q[i]->neighbors[k] ? to_string(q[i]->neighbors[k]->val) : "null"; }
        o += "]";
    }
    return o + "]";
}
'''


class Cpp(Lang):
    id, name, ext, tools = "cpp", "C++17", "cpp", ("g++",)
    PRIM = {"int": "int", "long": "long long", "double": "double", "bool": "bool", "string": "string", "char": "char"}
    PCH_DIR = os.environ.get("HEIST_PCH_DIR", "/opt/pch")

    def tname(self, t):
        if t[0] == "prim":
            return self.PRIM[t[1]]
        if t[0] in ("arr", "list"):
            return "vector<%s>" % self.tname(t[1])
        return t[1] + "*"

    def lit(self, t, v):
        if t[0] == "prim":
            p = t[1]
            if p == "int":
                return "(-2147483647-1)" if v == INT_MIN else str(v)
            if p == "long":
                return "(-9223372036854775807LL-1)" if v == LONG_MIN else "%dLL" % v
            if p == "double":
                return fmt_double(v)
            if p == "bool":
                return "true" if v else "false"
            if p == "string":
                return "string(%s)" % _esc(v, '"', lambda o: "\\%03o" % o)
            return _esc(v, "'", lambda o: "\\%03o" % o)
        if t[0] in ("arr", "list"):
            return "%s{%s}" % (self.tname(t), ", ".join(self.lit(t[1], x) for x in v))
        if t[1] == "ListNode":
            return "__mkl(vector<int>{%s})" % ", ".join(str(x) for x in v)
        if t[1] == "Node":
            return "__mkg(vector<vector<int>>{%s})" % ", ".join("{%s}" % ", ".join(map(str, r)) for r in v)
        return "__mkt(vector<long long>{%s})" % ", ".join("__NUL" if x is None else str(x) for x in v)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += ("/**\n * Definition for singly-linked list.\n * struct ListNode {\n *     int val;\n *     ListNode *next;\n"
                  " *     ListNode() : val(0), next(nullptr) {}\n *     ListNode(int x) : val(x), next(nullptr) {}\n"
                  " *     ListNode(int x, ListNode *next) : val(x), next(next) {}\n * };\n */\n")
        if _uses(fn, "TreeNode"):
            s += ("/**\n * Definition for a binary tree node.\n * struct TreeNode {\n *     int val;\n *     TreeNode *left;\n"
                  " *     TreeNode *right;\n *     TreeNode() : val(0), left(nullptr), right(nullptr) {}\n"
                  " *     TreeNode(int x) : val(x), left(nullptr), right(nullptr) {}\n"
                  " *     TreeNode(int x, TreeNode *left, TreeNode *right) : val(x), left(left), right(right) {}\n * };\n */\n")
        if _uses(fn, "Node"):
            s += "/*\n// Definition for a Node.\n" + CPP_NODE + "*/\n\n"
        return s

    def ptype(self, t):
        return self.tname(t) + "&" if t[0] in ("arr", "list") else self.tname(t)

    def _ps(self, params, design=False):
        # LeetCode's design classes take strings and scalars by value, vectors by reference
        return ", ".join("%s %s" % (self.ptype(p.t), p.name) for p in params if p.passed)

    def starter(self, fn):
        if fn.design:
            out = self.node_comment(fn) + "class %s {\npublic:\n" % fn.cls
            if fn.roundtrip is None:
                out += "    %s(%s) {\n        \n    }\n    \n" % (fn.cls, self._ps(fn.ctor.params))
            out += "    \n".join("    %s %s(%s) {\n        \n    }\n" % ("void" if m.ret[0] == "void" else self.tname(m.ret), m.name, self._ps(m.params))
                                for m in fn.mlist)
            out += "};\n"
            if fn.roundtrip:
                expr = ", ".join(p.name for p in fn.P)
                for m in fn.roundtrip:
                    expr = "%s.%s(%s)" % (fn.cls.lower(), m.name, expr)
                return out + "\n// Your %s object will be instantiated and called as such:\n// %s %s;\n// %s;\n" % (fn.cls, fn.cls, fn.cls.lower(), expr)
            return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * %s* obj = new %s(%s);\n */\n" % (
                fn.cls, fn.cls, fn.cls, ", ".join(p.name for p in fn.ctor.params))
        ret = "void" if fn.out_arg is not None else self.tname(fn.ret)
        return self.node_comment(fn) + "class Solution {\npublic:\n    %s %s(%s) {\n        \n    }\n};\n" % (ret, fn.name, self._ps(fn.P))

    def _wrap(self, i, body):
        return ('    { cout << "\\x1e" "BEGIN %d\\n" << flush;\n' % i +
                "        try {\n" + body +
                '            cout << "\\x1e" "END %d " << __t << " " << __out << "\\n" << flush;\n' % i +
                '        } catch (const exception& __e) { cout << "\\x1e" "ERR %d " << __q(string("Exception: ") + __e.what()) << "\\n" << flush; }\n' % i +
                '        catch (...) { cout << "\\x1e" "ERR %d " << __q("Unknown exception thrown") << "\\n" << flush; }\n    }\n' % i)

    def build(self, fn, code, cases):
        code = code.rstrip() + "\n"
        tests = []
        for i, args in enumerate(cases):
            if fn.is_ops:
                ops, al = args
                b = ["            auto __s = chrono::steady_clock::now();\n", '            string __out = "[null";\n',
                     "            %s* __o = new %s(%s);\n" % (fn.cls, fn.cls, ", ".join(self.lit(p.t, v) for p, v in zip(fn.ctor.params, al[0])))]
                for k, (op, a) in enumerate(zip(ops[1:], al[1:])):
                    m = fn.methods[op]
                    decl = "".join("            %s __v%d_%d = %s;\n" % (self.tname(p.t), k, j, self.lit(p.t, v))
                                   for j, (p, v) in enumerate(zip(m.params, a)))
                    call = "__o->%s(%s)" % (op, ", ".join("__v%d_%d" % (k, j) for j in range(len(m.params))))
                    if m.ret[0] == "void":
                        b.append('%s            %s; __out += ",null";\n' % (decl, call))
                    else:
                        b.append('%s            __out += ","; __out += __j(%s);\n' % (decl, call))
                b.append('            __out += "]";\n            string __t = __ms(__s);\n')
                tests.append(self._wrap(i, "".join(b)))
                continue
            decls, after = "", ""
            for k, (p, v) in enumerate(zip(fn.P, args)):
                if p.role == "nodeIn":
                    decls += "            TreeNode* a%d = __find(a%d, %d);\n" % (k, p.target_idx, v)
                else:
                    decls += "            %s a%d = %s;\n" % (self.tname(p.value_type), k, self.lit(p.value_type, v))
                if p.role == "cycle":
                    after += "            __cyc(a%d, a%d);\n" % (p.target_idx, k)
            argl = ", ".join("a%d" % k for k, _ in fn.call_params)
            if fn.roundtrip:
                call, prev = "", argl
                for j, m in enumerate(fn.roundtrip):
                    call += "            %s __c%d; auto __x%d = __c%d.%s(%s);\n" % (fn.cls, j, j, j, m.name, prev)
                    prev = "__x%d" % j
                call += "            auto& __r = %s;\n" % prev
            elif fn.out_arg is not None:
                call = "            __sol.%s(%s);\n            auto& __r = a%d;\n" % (fn.name, argl, fn.out_arg)
            else:
                call = "            auto __r = __sol.%s(%s);\n" % (fn.name, argl)
            tests.append(self._wrap(i, decls + after +
                                    ("" if fn.roundtrip else "            Solution __sol;\n") +
                                    "            auto __s = chrono::steady_clock::now();\n" + call +
                                    "            string __t = __ms(__s);\n            string __out = __j(__r);\n"))
        graph = _uses(fn, "Node")
        pre = CPP_PRELUDE.replace('#line 1 "solution.cpp"', (CPP_NODE if graph else "") + '#line 1 "solution.cpp"')
        src = pre + code + CPP_HARNESS.replace("%TESTS%", "".join(tests)).replace("%GRAPH%", CPP_GRAPH if graph else "")
        cmd = ["g++", "-std=c++17", "-O2", "-pipe"]
        if os.path.exists(os.path.join(self.PCH_DIR, "bits", "stdc++.h.gch")):
            cmd += ["-I", self.PCH_DIR]
        return Program({"main.cpp": src}, ["./prog"], compile=cmd + ["-o", "prog", "main.cpp"])


# ===================================================================== Go

GO_PRELUDE_PKGS = ["bytes", "container/heap", "encoding/json", "fmt", "math", "math/bits", "os", "reflect",
                   "runtime/debug", "sort", "strconv", "strings", "time", "unicode"]
GO_USE = ["bytes.Equal", "heap.Init", "json.Marshal", "fmt.Sprint", "math.MaxInt32", "bits.OnesCount",
          "os.Stdout", "reflect.ValueOf", "debug.Stack", "sort.Ints", "strconv.Itoa", "strings.Split",
          "time.Now", "unicode.IsLetter"]

GO_HARNESS = r'''
//line harness.go:1
func __q(s string) string { b, _ := json.Marshal(s); return string(b) }
func __jf(f float64) string { return strconv.FormatFloat(f, 'g', -1, 64) }
func __j(v interface{}) string {
	switch x := v.(type) {
	case nil:
		return "null"
	case *ListNode:
		var sb strings.Builder
		sb.WriteByte('[')
		for k := 0; x != nil && k < 100000; k++ {
			if k > 0 {
				sb.WriteByte(',')
			}
			sb.WriteString(strconv.Itoa(x.Val))
			x = x.Next
		}
		sb.WriteByte(']')
		return sb.String()
	case *TreeNode:
		if x == nil {
			return "[]"
		}
		q := []*TreeNode{x}
		o := []string{}
		for i := 0; i < len(q) && len(q) < 400000; i++ {
			c := q[i]
			if c == nil {
				o = append(o, "null")
				continue
			}
			o = append(o, strconv.Itoa(c.Val))
			q = append(q, c.Left, c.Right)
		}
		for len(o) > 0 && o[len(o)-1] == "null" {
			o = o[:len(o)-1]
		}
		return "[" + strings.Join(o, ",") + "]"
	case byte:
		return __q(string(rune(x)))
	case string:
		return __q(x)
	case bool:
		if x {
			return "true"
		}
		return "false"
	case float64:
		return __jf(x)
	case float32:
		return __jf(float64(x))
	case int, int64, int32, int16, int8, uint, uint64, uint32, uint16:
		return fmt.Sprint(x)
	}
	rv := reflect.ValueOf(v)
	if rv.Kind() == reflect.Slice || rv.Kind() == reflect.Array {
		var sb strings.Builder
		sb.WriteByte('[')
		for i := 0; i < rv.Len(); i++ {
			if i > 0 {
				sb.WriteByte(',')
			}
			sb.WriteString(__j(rv.Index(i).Interface()))
		}
		sb.WriteByte(']')
		return sb.String()
	}
	return __q(fmt.Sprint(v))
}
func __mkl(a []int) *ListNode {
	var h *ListNode
	for i := len(a) - 1; i >= 0; i-- {
		h = &ListNode{Val: a[i], Next: h}
	}
	return h
}
func __mkt(a []interface{}) *TreeNode {
	if len(a) == 0 || a[0] == nil {
		return nil
	}
	root := &TreeNode{Val: a[0].(int)}
	q := []*TreeNode{root}
	i, qi := 1, 0
	for i < len(a) && qi < len(q) {
		n := q[qi]
		qi++
		if i < len(a) && a[i] != nil {
			n.Left = &TreeNode{Val: a[i].(int)}
			q = append(q, n.Left)
		}
		i++
		if i < len(a) && a[i] != nil {
			n.Right = &TreeNode{Val: a[i].(int)}
			q = append(q, n.Right)
		}
		i++
	}
	return root
}
func __cyc(h *ListNode, pos int) {
	if pos < 0 || h == nil {
		return
	}
	ns := []*ListNode{}
	for h != nil {
		ns = append(ns, h)
		h = h.Next
	}
	ns[len(ns)-1].Next = ns[pos]
}
func __find(r *TreeNode, v int) *TreeNode {
	st := []*TreeNode{r}
	for len(st) > 0 {
		n := st[len(st)-1]
		st = st[:len(st)-1]
		if n == nil {
			continue
		}
		if n.Val == v {
			return n
		}
		st = append(st, n.Left, n.Right)
	}
	panic(fmt.Sprint("no node with value ", v, " in the tree"))
}
func __panic(i int, r interface{}) {
	msg := fmt.Sprint("panic: ", r)
	for _, line := range strings.Split(string(debug.Stack()), "\n") {
		if strings.Contains(line, "solution.go:") {
			msg += "\n    at " + strings.TrimSpace(line)
		}
	}
	fmt.Print("\x1eERR " + strconv.Itoa(i) + " " + __q(msg) + "\n")
}
'''

GO_GRAPH = r'''
var __GIN = map[*Node]bool{}

func __mkg(adj [][]int) *Node {
	if len(adj) == 0 {
		return nil
	}
	ns := make([]*Node, len(adj))
	for i := range adj {
		ns[i] = &Node{Val: i + 1}
	}
	for i, nb := range adj {
		for _, x := range nb {
			ns[i].Neighbors = append(ns[i].Neighbors, ns[x-1])
		}
	}
	for _, n := range ns {
		__GIN[n] = true
	}
	return ns[0]
}
func __jg(n *Node) string {
	if n == nil {
		return "[]"
	}
	seen := map[*Node]bool{n: true}
	q := []*Node{n}
	for i := 0; i < len(q) && len(q) < 100000; i++ {
		for _, m := range q[i].Neighbors {
			if m != nil && !seen[m] {
				seen[m] = true
				q = append(q, m)
			}
		}
	}
	for _, m := range q {
		if __GIN[m] {
			return __q("not a deep copy: the returned graph reuses nodes from the input")
		}
	}
	sort.Slice(q, func(a, b int) bool { return q[a].Val < q[b].Val })
	parts := make([]string, len(q))
	for i, c := range q {
		nb := make([]string, len(c.Neighbors))
		for k, m := range c.Neighbors {
			if m == nil {
				nb[k] = "null"
			} else {
				nb[k] = strconv.Itoa(m.Val)
			}
		}
		parts[i] = "[" + strings.Join(nb, ",") + "]"
	}
	return "[" + strings.Join(parts, ",") + "]"
}
'''


class Go(Lang):
    id, name, ext, tools = "go", "Go", "go", ("go",)
    PRIM = {"int": "int", "long": "int64", "double": "float64", "bool": "bool", "string": "string", "char": "byte"}

    def tname(self, t):
        if t[0] == "prim":
            return self.PRIM[t[1]]
        if t[0] in ("arr", "list"):
            return "[]" + self.tname(t[1])
        return "*" + t[1]

    def lit(self, t, v):
        if t[0] == "prim":
            p = t[1]
            if p == "long" and v == LONG_MIN:
                return "(-9223372036854775807 - 1)"
            if p in ("int", "long"):
                return str(v)
            if p == "double":
                return fmt_double(v)
            if p == "bool":
                return "true" if v else "false"
            if p == "string":
                return _esc(v, '"', lambda o: "\\x%02x" % o)
            return _esc(v, "'", lambda o: "\\x%02x" % o)
        if t[0] in ("arr", "list"):
            return "%s{%s}" % (self.tname(t), ", ".join(self.lit(t[1], x) for x in v))
        if t[1] == "ListNode":
            return "__mkl([]int{%s})" % ", ".join(str(x) for x in v)
        if t[1] == "Node":
            return "__mkg([][]int{%s})" % ", ".join("{%s}" % ", ".join(map(str, r)) for r in v)
        return "__mkt([]interface{}{%s})" % ", ".join("nil" if x is None else str(x) for x in v)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += "/**\n * Definition for singly-linked list.\n * type ListNode struct {\n *     Val int\n *     Next *ListNode\n * }\n */\n"
        if _uses(fn, "TreeNode"):
            s += ("/**\n * Definition for a binary tree node.\n * type TreeNode struct {\n *     Val int\n"
                  " *     Left *TreeNode\n *     Right *TreeNode\n * }\n */\n")
        if _uses(fn, "Node"):
            s += "/**\n * Definition for a Node.\n * type Node struct {\n *     Val int\n *     Neighbors []*Node\n * }\n */\n\n"
        return s

    def _ps(self, params):
        return ", ".join("%s %s" % (p.name, self.tname(p.t)) for p in params if p.passed)

    def starter(self, fn):
        if fn.design:
            recv = "codec" if fn.roundtrip else "this"
            out = self.node_comment(fn) + "type %s struct {\n    \n}\n\n" % fn.cls
            if fn.roundtrip is None:
                out += "\nfunc Constructor(%s) %s {\n    \n}\n\n" % (self._ps(fn.ctor.params), fn.cls)
            for m in fn.mlist:
                ret = "" if m.ret[0] == "void" else " " + self.tname(m.ret)
                out += "\nfunc (%s *%s) %s(%s)%s {\n    \n}\n\n" % (recv, fn.cls, _cap(m.name), self._ps(m.params), ret)
            if fn.roundtrip:
                expr = ", ".join(p.name for p in fn.P)
                for m in fn.roundtrip:
                    expr = "%s.%s(%s)" % (recv, _cap(m.name), expr)
                return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * var %s %s\n * %s\n */\n" % (
                    fn.cls, recv, fn.cls, expr)
            return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * obj := Constructor(%s);\n */\n" % (
                fn.cls, ", ".join(p.name for p in fn.ctor.params))
        ret = "" if fn.out_arg is not None else " " + self.tname(fn.ret)
        return self.node_comment(fn) + "func %s(%s)%s {\n    \n}\n" % (fn.name, self._ps(fn.P), ret)

    def ser(self, t, expr):
        return ("__jg(%s)" if t == ("node", "Node") else "__j(%s)") % expr

    def _wrap(self, i, body):
        return ("func __t%d() {\n" % i + '\tfmt.Print("\\x1eBEGIN %d\\n")\n' % i +
                "\tdefer func() {\n\t\tif r := recover(); r != nil {\n\t\t\t__panic(%d, r)\n\t\t}\n\t}()\n" % i +
                body + '\tfmt.Print("\\x1eEND %d " + strconv.FormatFloat(__ms, \'f\', 3, 64) + " " + __out + "\\n")\n}\n' % i)

    @staticmethod
    def extract_imports(code):
        lines = code.split("\n")
        specs = []
        i = 0
        while i < len(lines):
            s = lines[i].strip()
            if re.match(r"^package\s+\w+", s):
                lines[i] = ""
            elif re.match(r"^import\s*[(\"\w]", s):
                rest = s[len("import"):].strip()
                if rest.startswith("("):
                    buf = rest[1:]
                    while True:
                        lines[i] = ""
                        if ")" in buf:
                            specs += re.findall(r'(?:[\w.]+\s+)?"[^"]+"', buf[:buf.index(")")])
                            break
                        specs += re.findall(r'(?:[\w.]+\s+)?"[^"]+"', buf)
                        i += 1
                        if i >= len(lines):
                            break
                        buf = lines[i]
                else:
                    specs += re.findall(r'(?:[\w.]+\s+)?"[^"]+"', rest)
                    lines[i] = ""
            i += 1
        return "\n".join(lines), specs

    def build(self, fn, code, cases):
        code, specs = self.extract_imports(code)
        code = code.rstrip() + "\n"
        imports = ['"%s"' % p for p in GO_PRELUDE_PKGS]
        for sp in specs:
            m = re.match(r'(?:([\w.]+)\s+)?"([^"]+)"', sp)
            if m and m.group(1) is None and m.group(2) in GO_PRELUDE_PKGS:
                continue
            imports.append(sp)
        head = ("package main\n\nimport (\n" + "".join("\t%s\n" % s for s in _dedupe(imports)) + ")\n\n" +
                "".join("var _ = %s\n" % u for u in GO_USE) +
                "\ntype ListNode struct {\n\tVal  int\n\tNext *ListNode\n}\n"
                "type TreeNode struct {\n\tVal   int\n\tLeft  *TreeNode\n\tRight *TreeNode\n}\n\n//line solution.go:1\n")
        rt = fn.result_type
        tests = []
        for i, args in enumerate(cases):
            if fn.is_ops:
                ops, al = args
                body = ['\t__s := time.Now()\n\t__b := []string{"null"}\n',
                        "\t__o := Constructor(%s)\n" % ", ".join(self.lit(p.t, v) for p, v in zip(fn.ctor.params, al[0]))]
                for op, a in zip(ops[1:], al[1:]):
                    m = fn.methods[op]
                    call = "__o.%s(%s)" % (_cap(op), ", ".join(self.lit(p.t, v) for p, v in zip(m.params, a)))
                    if m.ret[0] == "void":
                        body.append('\t%s\n\t__b = append(__b, "null")\n' % call)
                    else:
                        body.append("\t__b = append(__b, %s)\n" % self.ser(m.ret, call))
                body.append('\t__out := "[" + strings.Join(__b, ",") + "]"\n'
                            "\t__ms := float64(time.Since(__s).Nanoseconds()) / 1e6\n")
                tests.append(self._wrap(i, "".join(body)))
                continue
            decls, after = "", ""
            for k, (p, v) in enumerate(zip(fn.P, args)):
                if p.role == "nodeIn":
                    decls += "\tvar a%d *TreeNode = __find(a%d, %d)\n" % (k, p.target_idx, v)
                else:
                    decls += "\tvar a%d %s = %s\n" % (k, self.tname(p.value_type), self.lit(p.value_type, v))
                if p.role == "cycle":
                    after += "\t__cyc(a%d, a%d)\n" % (p.target_idx, k)
            argl = ", ".join("a%d" % k for k, _ in fn.call_params)
            if fn.roundtrip:
                call, prev = "", argl
                for j, m in enumerate(fn.roundtrip):
                    call += "\t__c%d := %s{}\n\t__x%d := __c%d.%s(%s)\n" % (j, fn.cls, j, j, _cap(m.name), prev)
                    prev = "__x%d" % j
                call += "\t__r := %s\n" % prev
            elif fn.out_arg is not None:
                call = "\t%s(%s)\n\t__r := a%d\n" % (fn.name, argl, fn.out_arg)
            else:
                call = "\t__r := %s(%s)\n" % (fn.name, argl)
            tests.append(self._wrap(i, decls + after + "\t__s := time.Now()\n" + call +
                                    "\t__ms := float64(time.Since(__s).Nanoseconds()) / 1e6\n"
                                    "\t__out := %s\n" % self.ser(rt, "__r")))
        main = "func main() {\n" + "".join("\t__t%d()\n" % i for i in range(len(cases))) + "}\n"
        if _uses(fn, "Node"):
            head = head.replace("\n//line solution.go:1\n", "type Node struct {\n\tVal       int\n\tNeighbors []*Node\n}\n\n//line solution.go:1\n")
        src = head + code + GO_HARNESS + (GO_GRAPH if _uses(fn, "Node") else "") + "".join(tests) + main
        return Program({"main.go": src}, ["./prog"], compile=["go", "build", "-o", "prog", "main.go"])


# =================================================================== Rust

RUST_PRELUDE = '''#![allow(unused, dead_code, non_snake_case, unused_imports, unused_mut, unused_variables, non_camel_case_types, unused_parens)]
mod __lc {
    #[derive(PartialEq, Eq, Clone, Debug)]
    pub struct ListNode { pub val: i32, pub next: Option<Box<ListNode>> }
    impl ListNode { #[inline] pub fn new(val: i32) -> Self { ListNode { next: None, val } } }
    #[derive(Debug, PartialEq, Eq)]
    pub struct TreeNode { pub val: i32, pub left: Option<std::rc::Rc<std::cell::RefCell<TreeNode>>>, pub right: Option<std::rc::Rc<std::cell::RefCell<TreeNode>>> }
    impl TreeNode { #[inline] pub fn new(val: i32) -> Self { TreeNode { val, left: None, right: None } } }
}
use __lc::{ListNode, TreeNode};
pub struct Solution;
'''

RUST_HARNESS = r'''
type __Tree = Option<std::rc::Rc<std::cell::RefCell<TreeNode>>>;
fn __q(s: &str) -> String {
    let mut o = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => o.push_str("\\\""), '\\' => o.push_str("\\\\"), '\n' => o.push_str("\\n"),
            '\r' => o.push_str("\\r"), '\t' => o.push_str("\\t"),
            c if (c as u32) < 0x20 => o.push_str(&format!("\\u{:04x}", c as u32)),
            c => o.push(c),
        }
    }
    o.push('"');
    o
}
trait __J { fn j(&self) -> String; }
impl __J for i32 { fn j(&self) -> String { self.to_string() } }
impl __J for i64 { fn j(&self) -> String { self.to_string() } }
impl __J for u32 { fn j(&self) -> String { self.to_string() } }
impl __J for u64 { fn j(&self) -> String { self.to_string() } }
impl __J for usize { fn j(&self) -> String { self.to_string() } }
impl __J for f64 { fn j(&self) -> String { format!("{:?}", self) } }
impl __J for bool { fn j(&self) -> String { self.to_string() } }
impl __J for char { fn j(&self) -> String { __q(&self.to_string()) } }
impl __J for String { fn j(&self) -> String { __q(self) } }
impl __J for &str { fn j(&self) -> String { __q(self) } }
impl<T: __J> __J for Vec<T> {
    fn j(&self) -> String { format!("[{}]", self.iter().map(|x| x.j()).collect::<Vec<_>>().join(",")) }
}
impl __J for Option<Box<ListNode>> {
    fn j(&self) -> String {
        let mut o = Vec::new(); let mut c = self.as_ref();
        while let Some(n) = c { if o.len() >= 100000 { break; } o.push(n.val.to_string()); c = n.next.as_ref(); }
        format!("[{}]", o.join(","))
    }
}
impl __J for __Tree {
    fn j(&self) -> String {
        let mut q: Vec<__Tree> = vec![self.clone()]; let mut o: Vec<String> = Vec::new(); let mut i = 0;
        if self.is_none() { return "[]".to_string(); }
        while i < q.len() && q.len() < 400000 {
            let c = q[i].clone(); i += 1;
            match c {
                None => o.push("null".to_string()),
                Some(n) => { let n = n.borrow(); o.push(n.val.to_string()); q.push(n.left.clone()); q.push(n.right.clone()); }
            }
        }
        while o.last().map(|s| s == "null").unwrap_or(false) { o.pop(); }
        format!("[{}]", o.join(","))
    }
}
fn __mkl(v: Vec<i32>) -> Option<Box<ListNode>> {
    let mut h: Option<Box<ListNode>> = None;
    for &x in v.iter().rev() { let mut n = Box::new(ListNode::new(x)); n.next = h; h = Some(n); }
    h
}
fn __mkt(v: Vec<Option<i32>>) -> __Tree {
    use std::rc::Rc; use std::cell::RefCell;
    if v.is_empty() || v[0].is_none() { return None; }
    let root = Rc::new(RefCell::new(TreeNode::new(v[0].unwrap())));
    let mut q = vec![root.clone()]; let (mut i, mut qi) = (1usize, 0usize);
    while i < v.len() && qi < q.len() {
        let n = q[qi].clone(); qi += 1;
        if i < v.len() { if let Some(x) = v[i] { let c = Rc::new(RefCell::new(TreeNode::new(x))); n.borrow_mut().left = Some(c.clone()); q.push(c); } } i += 1;
        if i < v.len() { if let Some(x) = v[i] { let c = Rc::new(RefCell::new(TreeNode::new(x))); n.borrow_mut().right = Some(c.clone()); q.push(c); } } i += 1;
    }
    Some(root)
}
fn __find(r: &__Tree, v: i32) -> __Tree {
    let mut st: Vec<__Tree> = vec![r.clone()];
    while let Some(n) = st.pop() {
        if let Some(rc) = n {
            if rc.borrow().val == v { return Some(rc.clone()); }
            let b = rc.borrow();
            st.push(b.left.clone());
            st.push(b.right.clone());
        }
    }
    panic!("no node with value {} in the tree", v);
}
static __PANIC: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());
fn __emit(s: String) { use std::io::Write; let mut o = std::io::stdout(); o.write_all(s.as_bytes()).ok(); o.flush().ok(); }
fn __run(i: usize, f: fn() -> (f64, String)) {
    __emit(format!("\x1eBEGIN {}\n", i));
    match std::panic::catch_unwind(f) {
        Ok((ms, s)) => __emit(format!("\x1eEND {} {:.3} {}\n", i, ms, s)),
        Err(_) => { let m = __PANIC.lock().map(|g| g.clone()).unwrap_or_default(); __emit(format!("\x1eERR {} {}\n", i, __q(&m))); }
    }
}
fn main() {
    std::panic::set_hook(Box::new(|info| { if let Ok(mut g) = __PANIC.lock() { *g = info.to_string(); } }));
    let h = std::thread::Builder::new().stack_size(256 << 20).spawn(|| {
%RUNS%
    }).unwrap();
    let _ = h.join();
}
'''


class Rust(Lang):
    id, name, ext, tools = "rust", "Rust", "rs", ("rustc",)
    PRIM = {"int": "i32", "long": "i64", "double": "f64", "bool": "bool", "string": "String", "char": "char"}

    def tname(self, t):
        if t[0] == "prim":
            return self.PRIM[t[1]]
        if t[0] in ("arr", "list"):
            return "Vec<%s>" % self.tname(t[1])
        if t[1] == "ListNode":
            return "Option<Box<ListNode>>"
        return "Option<Rc<RefCell<TreeNode>>>"

    def supports(self, fn):
        # Box-based lists can't hold a cycle and LeetCode has no Rust graph Node either
        return not (_uses(fn, "Node") or any(p.role == "cycle" for p in fn.P))

    def full(self, t):
        return self.tname(t).replace("Rc<RefCell<TreeNode>>", "std::rc::Rc<std::cell::RefCell<TreeNode>>")

    def lit(self, t, v):
        if t[0] == "prim":
            p = t[1]
            if p == "int":
                return "(-2147483647-1)" if v == INT_MIN else str(v)
            if p == "long":
                return "(-9223372036854775807i64-1)" if v == LONG_MIN else str(v)
            if p == "double":
                return fmt_double(v)
            if p == "bool":
                return "true" if v else "false"
            if p == "string":
                return "String::from(%s)" % _esc(v, '"', lambda o: "\\u{%x}" % o)
            return _esc(v, "'", lambda o: "\\u{%x}" % o)
        if t[0] in ("arr", "list"):
            return "vec![%s]" % ", ".join(self.lit(t[1], x) for x in v)
        if t[1] == "ListNode":
            return "__mkl(vec![%s])" % ", ".join(str(x) for x in v)
        return "__mkt(vec![%s])" % ", ".join("None" if x is None else "Some(%d)" % x for x in v)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += ("// Definition for singly-linked list.\n// #[derive(PartialEq, Eq, Clone, Debug)]\n// pub struct ListNode {\n"
                  "//   pub val: i32,\n//   pub next: Option<Box<ListNode>>\n// }\n//\n// impl ListNode {\n//   #[inline]\n"
                  "//   fn new(val: i32) -> Self {\n//     ListNode {\n//       next: None,\n//       val\n//     }\n//   }\n// }\n")
        if _uses(fn, "TreeNode"):
            s += ("// Definition for a binary tree node.\n// #[derive(Debug, PartialEq, Eq)]\n// pub struct TreeNode {\n"
                  "//   pub val: i32,\n//   pub left: Option<Rc<RefCell<TreeNode>>>,\n//   pub right: Option<Rc<RefCell<TreeNode>>>,\n// }\n//\n"
                  "// impl TreeNode {\n//   #[inline]\n//   pub fn new(val: i32) -> Self {\n//     TreeNode {\n//       val,\n"
                  "//       left: None,\n//       right: None\n//     }\n//   }\n// }\nuse std::rc::Rc;\nuse std::cell::RefCell;\n")
        return s

    def starter(self, fn):
        if fn.design:
            out = self.node_comment(fn) + "struct %s {\n\n}\n\n\n" % fn.cls
            out += ("/** \n * `&self` means the method takes an immutable reference.\n"
                    " * If you need a mutable reference, change it to `&mut self` instead.\n */\nimpl %s {\n" % fn.cls)
            out += "\n    fn new(%s) -> Self {\n        \n    }\n" % ", ".join("%s: %s" % (snake(p.name), self.tname(p.t)) for p in fn.ctor.params)
            for m in fn.mlist:
                ps = ", ".join(["&mut self" if m.mut else "&self"] + ["%s: %s" % (snake(p.name), self.tname(p.t)) for p in m.params])
                ret = "" if m.ret[0] == "void" else " -> " + self.tname(m.ret)
                out += "    \n    fn %s(%s)%s {\n        \n    }\n" % (snake(m.name), ps, ret)
            out += "}\n"
            if fn.roundtrip:
                expr = ", ".join(snake(p.name) for p in fn.P)
                for m in fn.roundtrip:
                    expr = "obj.%s(%s)" % (snake(m.name), expr)
                return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * let obj = %s::new();\n * let ans = %s;\n */\n" % (
                    fn.cls, fn.cls, expr)
            return out + "\n/**\n * Your %s object will be instantiated and called as such:\n * let obj = %s::new(%s);\n */\n" % (
                fn.cls, fn.cls, ", ".join(snake(p.name) for p in fn.ctor.params))
        ps = []
        for k, p in enumerate(fn.P):
            if not p.passed:
                continue
            ty = self.tname(p.t)
            ps.append("%s: %s" % (snake(p.name), "&mut " + ty if k == fn.out_arg else ty))
        ret = "" if fn.out_arg is not None else " -> " + self.tname(fn.ret)
        return self.node_comment(fn) + "impl Solution {\n    pub fn %s(%s)%s {\n        \n    }\n}\n" % (snake(fn.name), ", ".join(ps), ret)

    def build(self, fn, code, cases):
        code = re.sub(r"(?m)^\s*(pub\s+)?struct\s+Solution\s*;\s*$", "", code).rstrip() + "\n"
        if _uses(fn, "Node") or any(p.role == "cycle" for p in fn.P):
            raise ValueError("Rust isn't available for this problem (LeetCode doesn't offer it either).")
        tests, runs = [], []
        for i, args in enumerate(cases):
            if fn.is_ops:
                ops, al = args
                b = ['    let __s = std::time::Instant::now();\n    let mut __b: Vec<String> = vec!["null".to_string()];\n',
                     "    let mut __o = %s::new(%s);\n" % (fn.cls, ", ".join(self.lit(p.t, v) for p, v in zip(fn.ctor.params, al[0])))]
                for op, a in zip(ops[1:], al[1:]):
                    m = fn.methods[op]
                    call = "__o.%s(%s)" % (snake(op), ", ".join(self.lit(p.t, v) for p, v in zip(m.params, a)))
                    if m.ret[0] == "void":
                        b.append('    %s; __b.push("null".to_string());\n' % call)
                    else:
                        b.append("    __b.push((%s).j());\n" % call)
                b.append('    let __ms = __s.elapsed().as_secs_f64() * 1000.0;\n    (__ms, format!("[{}]", __b.join(",")))\n')
                tests.append("fn __t%d() -> (f64, String) {\n%s}\n" % (i, "".join(b)))
                runs.append("        __run(%d, __t%d);\n" % (i, i))
                continue
            decls = ""
            for k, (p, v) in enumerate(zip(fn.P, args)):
                if p.role == "nodeIn":
                    decls += "    let mut a%d: __Tree = __find(&a%d, %d);\n" % (k, p.target_idx, v)
                else:
                    decls += "    let mut a%d: %s = %s;\n" % (k, self.full(p.value_type), self.lit(p.value_type, v))
            argl = ", ".join(("&mut a%d" if k == fn.out_arg else "a%d") % k for k, _ in fn.call_params)
            if fn.roundtrip:
                call, prev = "", argl
                for j, m in enumerate(fn.roundtrip):
                    call += "    let __x%d = %s::new().%s(%s);\n" % (j, fn.cls, snake(m.name), prev)
                    prev = "__x%d" % j
                call += "    let __r = %s;\n    let __ms = __s.elapsed().as_secs_f64() * 1000.0;\n" % prev
            else:
                call = "Solution::%s(%s)" % (snake(fn.name), argl)
                if fn.out_arg is not None:
                    call = "    %s;\n    let __ms = __s.elapsed().as_secs_f64() * 1000.0;\n    let __r = a%d;\n" % (call, fn.out_arg)
                else:
                    call = "    let __r = %s;\n    let __ms = __s.elapsed().as_secs_f64() * 1000.0;\n" % call
            tests.append("fn __t%d() -> (f64, String) {\n%s    let __s = std::time::Instant::now();\n%s    (__ms, __r.j())\n}\n"
                         % (i, decls, call))
            runs.append("        __run(%d, __t%d);\n" % (i, i))
        src = RUST_PRELUDE + code + RUST_HARNESS.replace("%RUNS%", "".join(runs)) + "".join(tests)
        fix = line_fixer(r"main\.rs:(\d+)", "solution.rs", _count_lines(RUST_PRELUDE), _count_lines(code))
        return Program({"main.rs": src}, ["./prog"],
                       compile=["rustc", "--edition", "2021", "-O", "-o", "prog", "main.rs"], fixer=fix)


LANGS = {l.id: l for l in (Python(), JavaScript(), Java(), Kotlin(), Cpp(), Go(), Rust())}
