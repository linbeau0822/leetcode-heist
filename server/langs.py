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


def _uses(fn, name):
    return any(uses_node(t, name) for _, t, _ in fn.params) or uses_node(fn.ret, name)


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
__cases = [
%CASES%
]
for __i, __f in enumerate(__cases):
    print('\x1eBEGIN %d' % __i, flush=True)
    try:
        __a = __f()
        __t = __ht.perf_counter()
        __r = Solution().%NAME%(*__a)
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
        return ("__mkl(%r)" if t[1] == "ListNode" else "__mkt(%r)") % (v,)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += ("# Definition for singly-linked list.\n# class ListNode:\n#     def __init__(self, val=0, next=None):\n"
                  "#         self.val = val\n#         self.next = next\n")
        if _uses(fn, "TreeNode"):
            s += ("# Definition for a binary tree node.\n# class TreeNode:\n#     def __init__(self, val=0, left=None, right=None):\n"
                  "#         self.val = val\n#         self.left = left\n#         self.right = right\n")
        return s

    def starter(self, fn):
        ps = "".join(", %s: %s" % (n, self.tname(t)) for n, t, _ in fn.params)
        if fn.out_arg is not None:
            ret, body = "None", '        """\n        Do not return anything, modify %s in-place instead.\n        """\n        pass\n' % fn.params[fn.out_arg][0]
        else:
            ret, body = self.tname(fn.ret), "        pass\n"
        return self.node_comment(fn) + "class Solution:\n    def %s(self%s) -> %s:\n%s" % (fn.name, ps, ret, body)

    def build(self, fn, code, cases):
        lines = []
        for args in cases:
            lines.append("    lambda: [" + ", ".join(self.lit(t, v) for (_, t, _), v in zip(fn.params, args)) + "],")
        rt = fn.result_type
        ser = "__hj.dumps(__serl(__r))" if rt == ("node", "ListNode") else \
              "__hj.dumps(__sert(__r))" if rt == ("node", "TreeNode") else "__hj.dumps(__conv(__r))"
        outarg = "        __r = __a[%d]\n" % fn.out_arg if fn.out_arg is not None else ""
        code = code.rstrip() + "\n"
        harness = (PY_HARNESS.replace("%CASES%", "\n".join(lines)).replace("%NAME%", fn.name)
                   .replace("%SER%", ser).replace("%OUTARG%", outarg))
        src = PY_PRELUDE + code + harness
        fix0 = line_fixer(r'File "[^"]*main\.py", line (\d+)', "solution.py", _count_lines(PY_PRELUDE),
                          _count_lines(code), fmt='File "{d}", line {n}')

        def fix(text):
            return re.sub(r'  File "harness", line \d+, in <module>\n(    .*\n)*?(?=  File|\w)', "", fix0(text))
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
const __cases = [
%CASES%
];
for (let __i = 0; __i < __cases.length; __i++) {
  process.stdout.write('\x1eBEGIN ' + __i + '\n');
  try {
    const __a = __cases[__i]();
    const __t = __perf.now();
    let __r = %NAME%(...__a);
    const __ms = __perf.now() - __t;
%OUTARG%    process.stdout.write('\x1eEND ' + __i + ' ' + __ms.toFixed(3) + ' ' + %SER% + '\n');
  } catch (e) {
    process.stdout.write('\x1eERR ' + __i + ' ' + JSON.stringify(String((e && e.stack) || e)) + '\n');
  }
}
})();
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
        return s

    def starter(self, fn):
        doc = "/**\n" + "".join(" * @param {%s} %s\n" % (self.doc(t), n) for n, t, _ in fn.params)
        if fn.out_arg is not None:
            doc += " * @return {void} Do not return anything, modify %s in-place instead.\n */\n" % fn.params[fn.out_arg][0]
        else:
            doc += " * @return {%s}\n */\n" % self.doc(fn.ret)
        return self.node_comment(fn) + doc + "var %s = function(%s) {\n    \n};\n" % (fn.name, ", ".join(n for n, _, _ in fn.params))

    def build(self, fn, code, cases):
        lines = ["  () => [" + ", ".join(self.lit(t, v) for (_, t, _), v in zip(fn.params, args)) + "]," for args in cases]
        rt = fn.result_type
        ser = "JSON.stringify(__serl(__r))" if rt == ("node", "ListNode") else \
              "JSON.stringify(__sert(__r))" if rt == ("node", "TreeNode") else "JSON.stringify(__conv(__r))"
        outarg = "    __r = __a[%d];\n" % fn.out_arg if fn.out_arg is not None else ""
        code = code.rstrip() + "\n"
        harness = (JS_HARNESS.replace("%CASES%", "\n".join(lines)).replace("%NAME%", fn.name)
                   .replace("%SER%", ser).replace("%OUTARG%", outarg))
        fix = line_fixer(r"main\.js:(\d+)", "solution.js", _count_lines(JS_PRELUDE), _count_lines(code))
        return Program({"main.js": JS_PRELUDE + code + harness}, ["node", "--stack-size=65500", "main.js"], fixer=fix)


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
        return s

    def starter(self, fn):
        ret = "void" if fn.out_arg is not None else self.tname(fn.ret)
        ps = ", ".join("%s %s" % (self.tname(t), n) for n, t, _ in fn.params)
        return self.node_comment(fn) + "class Solution {\n    public %s %s(%s) {\n        \n    }\n}\n" % (ret, fn.name, ps)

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
        else:
            body = ("List<?> l = (List<?>) o; Integer[] a = new Integer[l.size()]; for (int i = 0; i < a.length; i++) "
                    "a[i] = l.get(i) == null ? null : ((Number) l.get(i)).intValue(); return __H.mkt(a);")
        defs[key] = (name, "    static %s %s(Object o) { %s }\n" % (J, name, body))
        return name

    def build(self, fn, code, cases):
        code, imports = _hoist(code, r"^\s*import\s+(static\s+)?[\w.*]+\s*;\s*$")
        code, _ = _hoist(code, r"^\s*package\s+[\w.]+\s*;\s*$")
        code = re.sub(r"\bpublic(\s+final)?\s+class\s+Solution\b", "class Solution", code).rstrip() + "\n"
        defs = {}
        convs = [self.conv(t, defs) for _, t, _ in fn.params]
        tests = []
        rt = fn.result_type
        np_ = len(fn.params)
        for i in range(len(cases)):
            decls = "".join("        %s a%d = %s(__a.get(%d));\n" % (self.tname(t), k, convs[k], k)
                            for k, (_, t, _) in enumerate(fn.params))
            call = "new Solution().%s(%s)" % (fn.name, ", ".join("a%d" % k for k in range(np_)))
            if fn.out_arg is not None:
                call = "        %s;\n        %s __r = a%d;\n" % (call, self.tname(rt), fn.out_arg)
            else:
                call = "        %s __r = %s;\n" % (self.tname(rt), call)
            ser = "__H.sl(__r)" if rt == ("node", "ListNode") else "__H.st(__r)" if rt == ("node", "TreeNode") else "__H.s(__r)"
            tests.append(
                "    static void __t%d() {\n" % i +
                '        System.out.print("\\u001eBEGIN %d\\n"); System.out.flush();\n' % i +
                "        try {\n        List<?> __a = (List<?>) IN.get(%d);\n" % i + decls +
                "        long __s = System.nanoTime();\n" + call +
                "        double __ms = (System.nanoTime() - __s) / 1e6;\n" +
                '        System.out.print("\\u001eEND %d " + String.format(Locale.ROOT, "%%.3f", __ms) + " " + %s + "\\n");\n' % (i, ser) +
                "        } catch (Throwable __e) {\n" +
                '            System.out.print("\\u001eERR %d " + __H.q(__H.trace(__e)) + "\\n");\n' % i +
                "        }\n        System.out.flush();\n    }\n")
        main = ("public class Main {\n    static List<?> IN;\n    public static void main(String[] args) {\n        IN = __H.input();\n" +
                "".join("        __t%d();\n" % i for i in range(len(cases))) + "    }\n" +
                "".join(d for _, d in defs.values()) + "".join(tests) + "}\n")
        head = "\n".join(_dedupe(JAVA_IMPORTS + imports)) + "\n" + main + JAVA_HELPERS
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
        return s

    def starter(self, fn):
        ps = ", ".join("%s: %s" % (n, self.tname(t)) for n, t, _ in fn.params)
        ret = "" if fn.out_arg is not None else ": " + self.tname(fn.ret)
        return self.node_comment(fn) + "class Solution {\n    fun %s(%s)%s {\n        \n    }\n}\n" % (fn.name, ps, ret)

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
            ctor = K if K in self.PRIM_ARR.values() else K
            body = "(o as List<*>).let { l -> %s(l.size) { %s(l[it]) } }" % (ctor, inner)
        elif t[0] == "list":
            inner = self.conv(t[1], defs)
            body = "(o as List<*>).map { %s(it) }" % inner
        elif t[1] == "ListNode":
            body = "(o as List<*>).let { l -> __H.mkl(IntArray(l.size) { (l[it] as Number).toInt() }) }"
        else:
            body = "(o as List<*>).let { l -> __H.mkt(Array<Int?>(l.size) { (l[it] as Number?)?.toInt() }) }"
        defs[key] = (name, "fun %s(o: Any?): %s = %s\n" % (name, K, body))
        return name

    def build(self, fn, code, cases):
        code, imports = _hoist(code, r"^\s*import\s+[\w.*`]+(\s+as\s+\w+)?\s*;?\s*$")
        code, _ = _hoist(code, r"^\s*package\s+[\w.]+\s*;?\s*$")
        code = code.rstrip() + "\n"
        rt = fn.result_type
        defs = {}
        convs = [self.conv(t, defs) for _, t, _ in fn.params]
        tests = []
        for i in range(len(cases)):
            decls = "".join("        val a%d: %s = %s(__a[%d])\n" % (k, self.tname(t), convs[k], k)
                            for k, (_, t, _) in enumerate(fn.params))
            call = "Solution().%s(%s)" % (fn.name, ", ".join("a%d" % k for k in range(len(fn.params))))
            if fn.out_arg is not None:
                call = "        %s\n        val __r = a%d\n" % (call, fn.out_arg)
            else:
                call = "        val __r = %s\n" % call
            ser = "__H.sl(__r)" if rt == ("node", "ListNode") else "__H.st(__r)" if rt == ("node", "TreeNode") else "__H.s(__r)"
            tests.append(
                "fun __t%d(__IN: List<*>) {\n" % i +
                '    print("\\u001eBEGIN %d\\n"); System.out.flush()\n' % i +
                "    try {\n        val __a = __IN[%d] as List<*>\n" % i + decls +
                "        val __s = System.nanoTime()\n" + call +
                "        val __ms = (System.nanoTime() - __s) / 1e6\n" +
                '        print("\\u001eEND %d " + String.format(java.util.Locale.ROOT, "%%.3f", __ms) + " " + %s + "\\n")\n' % (i, ser) +
                "    } catch (__e: Throwable) {\n" +
                '        print("\\u001eERR %d " + __H.q(__H.trace(__e)) + "\\n")\n' % i +
                "    }\n    System.out.flush()\n}\n")
        main = "fun main() {\n    val __IN = __H.input()\n" + "".join("    __t%d(__IN)\n" % i for i in range(len(cases))) + "}\n"
        head = "\n".join(_dedupe(KT_IMPORTS + imports)) + "\n" + KT_NODES
        fix = line_fixer(r"main\.kt:(\d+)", "Solution.kt", _count_lines(head), _count_lines(code))
        return Program({"main.kt": head + code + KT_HARNESS + "".join(d for _, d in defs.values()) + "".join(tests) + main,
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
static string __ms(chrono::steady_clock::time_point s) {
    double ms = chrono::duration<double, milli>(chrono::steady_clock::now() - s).count();
    char b[32]; snprintf(b, 32, "%.3f", ms); return b;
}
int main() {
%TESTS%
    return 0;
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
        return s

    def ptype(self, t):
        return self.tname(t) + "&" if t[0] in ("arr", "list") else self.tname(t)

    def starter(self, fn):
        ret = "void" if fn.out_arg is not None else self.tname(fn.ret)
        ps = ", ".join("%s %s" % (self.ptype(t), n) for n, t, _ in fn.params)
        return self.node_comment(fn) + "class Solution {\npublic:\n    %s %s(%s) {\n        \n    }\n};\n" % (ret, fn.name, ps)

    def build(self, fn, code, cases):
        code = code.rstrip() + "\n"
        tests = []
        for i, args in enumerate(cases):
            decls = "".join("            %s a%d = %s;\n" % (self.tname(t), k, self.lit(t, v))
                            for k, ((_, t, _), v) in enumerate(zip(fn.params, args)))
            call = "__sol.%s(%s)" % (fn.name, ", ".join("a%d" % k for k in range(len(fn.params))))
            if fn.out_arg is not None:
                call = "            %s;\n            auto& __r = a%d;\n" % (call, fn.out_arg)
            else:
                call = "            auto __r = %s;\n" % call
            tests.append(
                '    { cout << "\\x1e" "BEGIN %d\\n" << flush;\n' % i +
                "        try {\n" + decls +
                "            Solution __sol;\n            auto __s = chrono::steady_clock::now();\n" + call +
                "            string __t = __ms(__s);\n"
                '            cout << "\\x1e" "END %d " << __t << " " << __j(__r) << "\\n" << flush;\n' % i +
                '        } catch (const exception& __e) { cout << "\\x1e" "ERR %d " << __q(string("Exception: ") + __e.what()) << "\\n" << flush; }\n' % i +
                '        catch (...) { cout << "\\x1e" "ERR %d " << __q("Unknown exception thrown") << "\\n" << flush; }\n    }\n' % i)
        src = CPP_PRELUDE + code + CPP_HARNESS.replace("%TESTS%", "".join(tests))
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
        return "__mkt([]interface{}{%s})" % ", ".join("nil" if x is None else str(x) for x in v)

    def node_comment(self, fn):
        s = ""
        if _uses(fn, "ListNode"):
            s += "/**\n * Definition for singly-linked list.\n * type ListNode struct {\n *     Val int\n *     Next *ListNode\n * }\n */\n"
        if _uses(fn, "TreeNode"):
            s += ("/**\n * Definition for a binary tree node.\n * type TreeNode struct {\n *     Val int\n"
                  " *     Left *TreeNode\n *     Right *TreeNode\n * }\n */\n")
        return s

    def starter(self, fn):
        ps = ", ".join("%s %s" % (n, self.tname(t)) for n, t, _ in fn.params)
        ret = "" if fn.out_arg is not None else " " + self.tname(fn.ret)
        return self.node_comment(fn) + "func %s(%s)%s {\n    \n}\n" % (fn.name, ps, ret)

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
            decls = "".join("\tvar a%d %s = %s\n" % (k, self.tname(t), self.lit(t, v))
                            for k, ((_, t, _), v) in enumerate(zip(fn.params, args)))
            call = "%s(%s)" % (fn.name, ", ".join("a%d" % k for k in range(len(fn.params))))
            if fn.out_arg is not None:
                call = "\t%s\n\t__r := a%d\n" % (call, fn.out_arg)
            else:
                call = "\t__r := %s\n" % call
            ser = "__j(__r)"
            tests.append(
                "func __t%d() {\n" % i +
                '\tfmt.Print("\\x1eBEGIN %d\\n")\n' % i +
                "\tdefer func() {\n\t\tif r := recover(); r != nil {\n\t\t\t__panic(%d, r)\n\t\t}\n\t}()\n" % i +
                decls + "\t__s := time.Now()\n" + call +
                "\t__ms := float64(time.Since(__s).Nanoseconds()) / 1e6\n" +
                '\tfmt.Print("\\x1eEND %d " + strconv.FormatFloat(__ms, \'f\', 3, 64) + " " + %s + "\\n")\n}\n' % (i, ser))
        main = "func main() {\n" + "".join("\t__t%d()\n" % i for i in range(len(cases))) + "}\n"
        src = head + code + GO_HARNESS + "".join(tests) + main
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
        ps = []
        for k, (n, t, _) in enumerate(fn.params):
            ty = self.tname(t)
            ps.append("%s: %s" % (snake(n), "&mut " + ty if k == fn.out_arg else ty))
        ret = "" if fn.out_arg is not None else " -> " + self.tname(fn.ret)
        return self.node_comment(fn) + "impl Solution {\n    pub fn %s(%s)%s {\n        \n    }\n}\n" % (snake(fn.name), ", ".join(ps), ret)

    def build(self, fn, code, cases):
        code = re.sub(r"(?m)^\s*(pub\s+)?struct\s+Solution\s*;\s*$", "", code).rstrip() + "\n"
        tests, runs = [], []
        for i, args in enumerate(cases):
            decls = "".join("    let mut a%d: %s = %s;\n" % (k, self.full(t), self.lit(t, v))
                            for k, ((_, t, _), v) in enumerate(zip(fn.params, args)))
            argl = ", ".join(("&mut a%d" if k == fn.out_arg else "a%d") % k for k in range(len(fn.params)))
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
