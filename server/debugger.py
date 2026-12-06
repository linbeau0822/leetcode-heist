"""Time-travel debugger: runs one test case and records every step of the user's code.

Python: sys.settrace in the child process.
JavaScript: node --inspect-brk, driven over the Chrome DevTools Protocol (tiny stdlib WebSocket client below).

Each step: {"l": line, "e": "call"|"line"|"return"|"exception", "s": [[frame_uid, function, line], ...] (top first),
            "v": {name: repr} (locals of the top frame), "o": stdout length so far, "r": return value repr, "x": exception}
"""
import base64
import json
import os
import re
import select
import shutil
import socket
import struct
import subprocess
import tempfile
import time

from langs import JS_NODE, LANGS, PY_NODE, _out_pos, _uses
import runner as _runner
from runner import _env, _big_stack
from typesys import FnSpec

MAX_STEPS = int(os.environ.get("HEIST_DEBUG_MAX_STEPS", "1500"))
TIMEOUT = float(os.environ.get("HEIST_DEBUG_TIMEOUT", "20"))
SUPPORTED = ("python", "javascript")


class DebugError(Exception):
    pass


# ====================================================================== Python

PY_DEBUG = r'''from typing import *
import collections, heapq, math, bisect, itertools, functools, string, re, sys
from collections import defaultdict, deque, Counter, OrderedDict
from functools import lru_cache, cache, reduce
from heapq import heappush, heappop, heapify
from math import inf, gcd, sqrt, ceil, floor
class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next
    def __repr__(self):
        out, n, seen = [], self, set()
        while n is not None and len(out) < 12:
            if id(n) in seen:
                out.append('cycle'); break
            seen.add(id(n)); out.append(repr(n.val)); n = n.next
        if n is not None and len(out) >= 12: out.append('...')
        return 'ListNode[' + ' -> '.join(out) + ']'
class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right
    def __repr__(self):
        return 'TreeNode(%r%s%s)' % (self.val, ', L' if self.left else '', ', R' if self.right else '')

import json as __j, io as __io, reprlib as __rl, traceback as __tb, types as __ty
sys.setrecursionlimit(20000)
def __mkl(a):
    h = None
    for x in reversed(a):
        h = ListNode(x, h)
    return h
def __mkt(a):
    if not a: return None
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
    if n is None: return []
    out = []; q = [n]; i = 0
    while i < len(q):
        c = q[i]; i += 1
        if c is None: out.append(None); continue
        out.append(c.val); q.append(c.left); q.append(c.right)
    while out and out[-1] is None: out.pop()
    return out
def __conv(x):
    if isinstance(x, ListNode): return __serl(x)
    if isinstance(x, TreeNode): return __sert(x)
    if isinstance(x, (list, tuple)): return [__conv(y) for y in x]
    return x
%EXTRA%

class __Limit(BaseException):
    pass
__R = __rl.Repr()
__R.maxstring = 70; __R.maxother = 90; __R.maxlong = 40; __R.maxlevel = 3; __R.maxdict = 10
__R.maxlist = __R.maxtuple = __R.maxset = __R.maxfrozenset = __R.maxdeque = __R.maxarray = 14
def __rep(v):
    try:
        return __R.repr(v)
    except Exception:
        return '<?>'
__SKIP = (__ty.ModuleType, __ty.FunctionType, __ty.BuiltinFunctionType, type)
__steps, __uids, __next, __out = [], {}, [0], __io.StringIO()
__MAX = %MAX%
def __rec(frame, ev, arg):
    if len(__steps) >= __MAX:
        raise __Limit()
    stack, f = [], frame
    while f is not None and f.f_code.co_filename == 'solution.py':
        stack.append([__uids.get(id(f), 0), f.f_code.co_name, f.f_lineno]); f = f.f_back
    loc = {}
    for k, v in list(frame.f_locals.items()):
        if k.startswith('__') or k == 'self' or isinstance(v, __SKIP):
            continue
        loc[k] = __rep(v)
        if len(loc) >= 40: break
    st = {'l': frame.f_lineno, 'e': ev, 's': stack, 'v': loc, 'o': __out.tell()}
    if ev == 'return': st['r'] = __rep(arg)
    if ev == 'exception': st['x'] = '%s: %s' % (arg[0].__name__, arg[1])
    __steps.append(st)
def __trace(frame, ev, arg):
    if frame.f_code.co_filename != 'solution.py':
        return None
    if ev == 'call':
        __next[0] += 1; __uids[id(frame)] = __next[0]
    __rec(frame, ev, arg)
    if ev == 'return':
        __uids.pop(id(frame), None)
    return __trace

__res = {}
try:
    __code = compile(open('solution.py', encoding='utf-8').read(), 'solution.py', 'exec')
except SyntaxError as __e:
    __res['compile_error'] = 'File "solution.py", line %s\n    %s\n%s: %s' % (__e.lineno, (__e.text or '').rstrip(), type(__e).__name__, __e.msg)
    __code = None
if __code is not None:
    try:
        exec(__code, globals())
        __a = %ARGS%
        sys.stdout = __out
        sys.settrace(__trace)
        try:
            __r = %CALL%
        finally:
            sys.settrace(None)
            sys.stdout = sys.__stdout__
%OUTARG%        __res['got'] = %SER%
    except __Limit:
        __res['truncated'] = True
    except BaseException:
        sys.settrace(None)
        sys.stdout = sys.__stdout__
        lines, skip = [], False
        for l in __tb.format_exc(limit=-8).splitlines():
            if 'main.py", line' in l:
                skip = True; continue
            if skip and l.startswith('    '):
                continue
            skip = False; lines.append(l)
        __res['error'] = '\n'.join(lines)
__res['stdout'] = __out.getvalue()[:20000]
with open('trace.json', 'w') as __f:
    __j.dump({'steps': __steps, 'result': __res}, __f)
'''


def _python(fn, code, args):
    lang = LANGS["python"]
    a, call, ser = lang.setup_call(fn, args)
    op = _out_pos(fn)
    outarg = "        __r = __a[%d]\n" % op if op is not None else ""
    head, rest = PY_DEBUG.split("\nimport json as __j", 1)
    src = head + "\n" + (PY_NODE if _uses(fn, "Node") else "") + "import json as __j" + rest
    src = (src.replace("%MAX%", str(MAX_STEPS)).replace("%CALL%", call).replace("%SER%", ser).replace("%OUTARG%", outarg)
           .replace("%ARGS%", a).replace("%EXTRA%", lang.extra(fn)))
    return {"main.py": src, "solution.py": code}, ["python3", "main.py"]


# ================================================================== JavaScript

JS_PRELUDE = r'''
function ListNode(val, next) { this.val = (val===undefined ? 0 : val); this.next = (next===undefined ? null : next); }
function TreeNode(val, left, right) { this.val = (val===undefined ? 0 : val); this.left = (left===undefined ? null : left); this.right = (right===undefined ? null : right); }
globalThis.__dbgfmt = function fmt(v, d) {
  d = d || 0;
  const lim = (s) => s.length > 110 ? s.slice(0, 108) + '..' : s;
  try {
    if (v === null) return 'null';
    if (v === undefined) return 'undefined';
    const t = typeof v;
    if (t === 'string') return lim(JSON.stringify(v));
    if (t === 'number' || t === 'boolean') return String(v);
    if (t === 'bigint') return String(v) + 'n';
    if (t === 'function') return 'function ' + (v.name || '(anonymous)');
    if (t === 'symbol') return v.toString();
    if (d > 2) return Array.isArray(v) ? 'Array(' + v.length + ')' : ((v.constructor && v.constructor.name) || 'Object');
    if (v instanceof ListNode) {
      const out = []; let n = v; const seen = new Set();
      while (n && out.length < 12) { if (seen.has(n)) { out.push('cycle'); n = null; break; } seen.add(n); out.push(fmt(n.val, 3)); n = n.next; }
      if (n) out.push('...');
      return 'ListNode[' + out.join(' -> ') + ']';
    }
    if (v instanceof TreeNode) return 'TreeNode(' + fmt(v.val, 3) + (v.left ? ', L' : '') + (v.right ? ', R' : '') + ')';
    if (Array.isArray(v) || ArrayBuffer.isView(v)) {
      const a = Array.from(Array.prototype.slice.call(v, 0, 14), (x) => fmt(x, d + 1));
      return lim('[' + a.join(', ') + (v.length > 14 ? ', ... (' + v.length + ')' : '') + ']');
    }
    if (v instanceof Map) {
      const a = []; for (const [k, x] of v) { if (a.length >= 10) { a.push('...'); break; } a.push(fmt(k, d + 1) + ' => ' + fmt(x, d + 1)); }
      return lim('Map(' + v.size + ') {' + a.join(', ') + '}');
    }
    if (v instanceof Set) {
      const a = []; for (const x of v) { if (a.length >= 12) { a.push('...'); break; } a.push(fmt(x, d + 1)); }
      return lim('Set(' + v.size + ') {' + a.join(', ') + '}');
    }
    const name = v.constructor && v.constructor.name && v.constructor.name !== 'Object' ? v.constructor.name + ' ' : '';
    const keys = Object.keys(v);
    return lim(name + '{' + keys.slice(0, 10).map((k) => k + ': ' + fmt(v[k], d + 1)).join(', ') + (keys.length > 10 ? ', ...' : '') + '}');
  } catch (e) { return '<?>'; }
};
'''

JS_MAIN = r'''
const vm = require('vm'), fs = require('fs'), path = require('path'), util = require('util');
globalThis.__out = ''; globalThis.__outLen = 0;
const __cap = (s) => { globalThis.__out += s; globalThis.__outLen = globalThis.__out.length; };
for (const k of ['log', 'info', 'warn', 'error', 'debug']) console[k] = (...a) => __cap(util.format(...a) + '\n');
const __res = {};
function __finish() {
  __res.stdout = globalThis.__out.slice(0, 20000);
  fs.writeFileSync('result.json', JSON.stringify(__res));
  process.exit(0);
}
vm.runInThisContext(fs.readFileSync('prelude.js', 'utf8'), { filename: path.resolve('prelude.js') });
try {
  vm.runInThisContext(fs.readFileSync('solution.js', 'utf8'), { filename: path.resolve('solution.js') });
} catch (e) { __res.compile_error = String((e && e.stack) || e).split('\n').filter((l) => !/main\.js|node:/.test(l)).join('\n'); __finish(); }
function __serl(n) { const o = []; while (n && o.length < 100000) { o.push(n.val); n = n.next; } return o; }
function __sert(n) {
  if (!n) return []; const o = [], q = [n]; let i = 0;
  while (i < q.length) { const c = q[i++]; if (!c) { o.push(null); continue; } o.push(c.val); q.push(c.left); q.push(c.right); }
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
function __run() {
  const __a = %ARGS%;
  let __r = %CALL%;
%OUTARG%  return %SER%;
}
try { __res.got = JSON.parse(JSON.stringify(__run()) ?? 'null'); }
catch (e) { __res.error = String((e && e.stack) || e).split('\n').filter((l) => !/main\.js|node:|prelude\.js/.test(l)).join('\n'); }
__finish();
'''


def _javascript(fn, code, args):
    lang = LANGS["javascript"]
    a, call, ser = lang.setup_call(fn, args)
    op = _out_pos(fn)
    outarg = "  __r = __a[%d];\n" % op if op is not None else ""
    main = (JS_MAIN.replace("%CALL%", call).replace("%SER%", ser).replace("%OUTARG%", outarg)
            .replace("%ARGS%", a).replace("%EXTRA%", lang.extra(fn)))
    prelude = JS_PRELUDE + (JS_NODE if _uses(fn, "Node") else "")
    return {"main.js": main, "prelude.js": prelude, "solution.js": code}


class WebSocket:
    """Just enough of RFC 6455 to talk to the V8 inspector on localhost."""

    def __init__(self, url, timeout=10):
        m = re.match(r"ws://([^:/]+):(\d+)(/.*)", url)
        if not m:
            raise DebugError("bad inspector url: %s" % url)
        host, port, path = m.group(1), int(m.group(2)), m.group(3)
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, port, key)).encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise DebugError("inspector closed during handshake")
            self.buf += chunk
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise DebugError("inspector refused the connection")

    def send(self, text):
        data = text.encode()
        n = len(data)
        hdr = bytes([0x81])
        if n < 126:
            hdr += bytes([0x80 | n])
        elif n < 65536:
            hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.sock.sendall(hdr + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _quickack(self):
        # ACK immediately so Node's Nagle algorithm doesn't stall ~40ms waiting on our delayed ACKs
        if hasattr(socket, "TCP_QUICKACK"):
            try:
                self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_QUICKACK, 1)
            except OSError:
                pass

    def _read(self, n):
        while len(self.buf) < n:
            self._quickack()
            chunk = self.sock.recv(65536)
            self._quickack()
            if not chunk:
                raise EOFError
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self):
        parts = []
        while True:
            b0, b1 = self._read(2)
            op, n = b0 & 0x0F, b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b1 & 0x80 else None
            data = self._read(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 0x8:
                raise EOFError
            if op == 0x9:
                self.sock.sendall(bytes([0x8A, 0x80 | len(data)]) + b"\0\0\0\0" + data)
                continue
            if op in (0x1, 0x2, 0x0):
                parts.append(data)
                if b0 & 0x80:
                    return b"".join(parts).decode("utf-8", "replace")

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class CDP:
    def __init__(self, ws, deadline):
        self.ws, self.deadline, self.next_id, self.events = ws, deadline, 0, []

    def call(self, method, **params):
        self.next_id += 1
        mid = self.next_id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            if time.time() > self.deadline:
                raise TimeoutError
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise DebugError("%s: %s" % (method, msg["error"].get("message")))
                return msg.get("result", {})
            if "method" in msg:
                self.events.append(msg)

    def event(self):
        if self.events:
            return self.events.pop(0)
        while True:
            if time.time() > self.deadline:
                raise TimeoutError
            msg = json.loads(self.ws.recv())
            if "method" in msg:
                return msg


def _fmt_remote(cdp, o):
    if not o:
        return "undefined"
    t = o.get("type")
    if t == "string":
        s = json.dumps(o.get("value", ""))
        return s if len(s) <= 110 else s[:108] + ".."
    if t in ("number", "boolean", "bigint"):
        return o.get("description", str(o.get("value")))
    if t == "undefined":
        return "undefined"
    if o.get("subtype") == "null":
        return "null"
    if o.get("objectId"):
        try:
            r = cdp.call("Runtime.callFunctionOn", objectId=o["objectId"], returnByValue=True, silent=True,
                         functionDeclaration="function(){ return globalThis.__dbgfmt(this) }")
            return r.get("result", {}).get("value", o.get("description", "?"))
        except DebugError:
            pass
    return o.get("description", t)


def _run_js(tmp, code_lines):
    proc = subprocess.Popen(["node", "--inspect-brk=127.0.0.1:0", "--stack-size=20000", "main.js"], cwd=tmp,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                            env=_env(), preexec_fn=_big_stack)
    deadline = time.time() + TIMEOUT
    url, err_buf = None, b""
    try:
        while url is None:
            r, _, _ = select.select([proc.stderr], [], [], max(0.05, deadline - time.time()))
            if not r or time.time() > deadline:
                raise DebugError("Node didn't start its inspector.")
            line = proc.stderr.readline()
            if not line:
                raise DebugError("Node exited early:\n" + err_buf.decode("utf-8", "replace"))
            err_buf += line
            m = re.search(rb"(ws://\S+)", line)
            if m:
                url = m.group(1).decode()
        ws = WebSocket(url)
        cdp = CDP(ws, deadline)
        steps, truncated, timed_out = [], False, False
        try:
            cdp.call("Runtime.enable")
            cdp.call("Debugger.enable")
            cdp.call("Debugger.setBlackboxPatterns", patterns=[r"main\.js$", r"prelude\.js$", r"^node:", r"internal/"])
            for i in range(code_lines):
                cdp.call("Debugger.setBreakpointByUrl", lineNumber=i, urlRegex=r"solution\.js$")
            cdp.call("Runtime.runIfWaitingForDebugger")
            prev = []   # [(name, uid)] bottom-up, to give frames stable ids
            next_uid = 0
            user_scripts = set()
            while True:
                ev = cdp.event()
                if ev["method"] == "Debugger.scriptParsed":
                    if re.search(r"solution\.js$", ev["params"].get("url", "")):
                        user_scripts.add(ev["params"]["scriptId"])
                    continue
                if ev["method"] == "Runtime.executionContextDestroyed":
                    break
                if ev["method"] != "Debugger.paused":
                    continue
                frames = ev["params"]["callFrames"]
                user = [f for f in frames if f["location"]["scriptId"] in user_scripts or re.search(r"solution\.js$", f.get("url", ""))]
                if not user or not any(f.get("functionName") == "__run" for f in frames):
                    cdp.call("Debugger.resume")
                    continue
                if frames[0] is not user[0]:
                    cdp.call("Debugger.stepOut")
                    continue
                if len(steps) >= MAX_STEPS:
                    truncated = True
                    proc.kill()
                    break
                top = user[0]
                names = [f.get("functionName") or "(anonymous)" for f in reversed(user)]
                ids, match, prev_ids = [], True, {p[1] for p in prev}
                for k, nm in enumerate(names):
                    if match and k < len(prev) and prev[k][0] == nm:
                        ids.append(prev[k][1])
                    else:
                        match = False
                        next_uid += 1
                        ids.append(next_uid)
                event_kind = "call" if ids[-1] not in prev_ids else "line"
                prev = list(zip(names, ids))
                variables = {}
                for sc in top.get("scopeChain", []):
                    if sc.get("type") not in ("local", "block", "closure", "catch"):
                        continue
                    props = cdp.call("Runtime.getProperties", objectId=sc["object"]["objectId"], ownProperties=True).get("result", [])
                    for p in props:
                        nm = p.get("name")
                        if nm in variables or nm in ("this", "arguments") or nm.startswith("__"):
                            continue
                        v = p.get("value")
                        if v and v.get("type") == "function":
                            continue
                        variables[nm] = _fmt_remote(cdp, v)
                        if len(variables) >= 40:
                            break
                out_len = cdp.call("Debugger.evaluateOnCallFrame", callFrameId=top["callFrameId"], expression="globalThis.__outLen",
                                   returnByValue=True, silent=True)
                step = {"l": top["location"]["lineNumber"] + 1, "e": event_kind,
                        "s": [[ids[len(ids) - 1 - k], f.get("functionName") or "(anonymous)", f["location"]["lineNumber"] + 1] for k, f in enumerate(user)],
                        "v": variables, "o": out_len.get("result", {}).get("value", 0)}
                if top.get("returnValue"):
                    step["e"] = "return"
                    step["r"] = _fmt_remote(cdp, top["returnValue"])
                steps.append(step)
                cdp.call("Debugger.stepInto")
        except (EOFError, OSError):
            pass
        except TimeoutError:
            timed_out = True
        finally:
            ws.close()
        try:
            proc.wait(timeout=max(0.5, deadline - time.time()))
        except subprocess.TimeoutExpired:
            timed_out = True
        return steps, truncated, timed_out
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


# ====================================================================== entry

def debug(problem, lang_id, code, args, expected=None, has_expected=False):
    if lang_id not in SUPPORTED:
        raise DebugError("The step debugger supports Python and JavaScript.")
    if not LANGS[lang_id].available():
        raise DebugError("%s is not installed here." % LANGS[lang_id].name)
    fn = FnSpec(problem["function"])
    fn.check_args(args)
    tmp = tempfile.mkdtemp(prefix="heist-dbg-")
    try:
        truncated = timed_out = False
        if lang_id == "python":
            files, cmd = _python(fn, code, args)
            for name, src in files.items():
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                    f.write(src)
            try:
                p = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=TIMEOUT, env=_env(), preexec_fn=_big_stack)
                stderr = p.stderr.decode("utf-8", "replace")
            except subprocess.TimeoutExpired:
                timed_out, stderr = True, ""
            try:
                with open(os.path.join(tmp, "trace.json"), encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = {"steps": [], "result": {"error": stderr[-4000:] or "The program crashed before it could be traced."}}
            steps, result = data["steps"], data["result"]
            truncated = bool(result.pop("truncated", False))
        else:
            files = _javascript(fn, code, args)
            for name, src in files.items():
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                    f.write(src)
            steps, truncated, timed_out = _run_js(tmp, code.count("\n") + 1)
            try:
                with open(os.path.join(tmp, "result.json"), encoding="utf-8") as f:
                    result = json.load(f)
            except (OSError, ValueError):
                result = {}
        if timed_out and not truncated:
            result["error"] = (result.get("error") or "") + "\nStopped: the run took longer than %ds." % TIMEOUT
        def clean(x):
            return x.replace(tmp + "/", "").replace("file://", "") if isinstance(x, str) else x
        for k in ("error", "compile_error"):
            result[k] = clean(result.get(k))
        out = {"steps": steps, "truncated": truncated, "max_steps": MAX_STEPS, "args": args,
               "stdout": result.get("stdout", ""), "error": result.get("error"), "compile_error": result.get("compile_error")}
        if "got" in result:
            out["got"] = result["got"]
        if has_expected:
            out["expected"] = expected
            if "got" in out and not out.get("error"):
                try:
                    out["pass"] = bool(_runner.grade(problem, args, expected, out["got"]))
                except Exception:
                    pass
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
