"""Heist City server: serves the game and grades code. Standard library only."""
import json
import mimetypes
import os
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import coach  # noqa: E402
import debugger  # noqa: E402
import leetcode  # noqa: E402
import runner  # noqa: E402
from game import SHOP, Store  # noqa: E402
from typesys import FnSpec, TypeError_  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WEB = os.path.join(ROOT, "web")
PROBLEM_DIR = os.environ.get("HEIST_PROBLEMS", os.path.join(ROOT, "problems"))
MAX_PARALLEL_RUNS = int(os.environ.get("HEIST_PARALLEL_RUNS", "2"))

run_slots = threading.Semaphore(MAX_PARALLEL_RUNS)
store = Store()


class Problems:
    """Loads problems/*.json, reloading automatically when files change."""

    def __init__(self, path):
        self.path = path
        self.sig = None
        self.items = {}
        self.lock = threading.Lock()

    def _signature(self):
        try:
            return tuple(sorted((f, os.path.getmtime(os.path.join(self.path, f)))
                                for f in os.listdir(self.path) if f.endswith(".json")))
        except FileNotFoundError:
            return ()

    def all(self):
        with self.lock:
            sig = self._signature()
            if sig != self.sig:
                items = {}
                for f, _ in sig:
                    try:
                        with open(os.path.join(self.path, f), encoding="utf-8") as fh:
                            p = json.load(fh)
                        FnSpec(p["function"])  # validate
                        p["_starters"] = runner.starters(p)
                        items[p["id"]] = p
                    except Exception as e:  # keep serving the rest
                        print("!! skipping problem %s: %s" % (f, e), file=sys.stderr)
                self.items, self.sig = items, sig
            return self.items

    def get(self, pid):
        return self.all().get(pid)

    def ordered(self):
        return sorted(self.all().values(), key=lambda p: (p.get("order", 9999), p["title"]))


problems = Problems(PROBLEM_DIR)
lc_sync = leetcode.Syncer(store, problems.get)


def summary(p):
    out = {"id": p["id"], "title": p["title"], "difficulty": p["difficulty"], "topic": p.get("topic", "Misc"),
           "order": p.get("order", 9999)}
    for k in ("hideUnlessSolved", "premium"):
        if p.get(k):
            out[k] = True
    return out


def detail(p):
    n = p.get("examples", min(3, len(p["tests"])))
    return {**summary(p), "description": p["description"], "constraints": p.get("constraints", []),
            "hints": p.get("hints", []), "function": FnSpec(p["function"]).client(), "compare": p.get("compare", "exact"),
            "checker": p.get("checker"),
            "examples": p["tests"][:n], "hidden_count": len(p["tests"]) - n, "starters": p["_starters"]}


def valid_day(s):
    return isinstance(s, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) is not None


class Handler(BaseHTTPRequestHandler):
    server_version = "HeistCity/1.0"

    def log_message(self, fmt, *args):
        if os.environ.get("HEIST_QUIET") != "1" and "/api/" in (args[0] if args else ""):
            sys.stderr.write("%s\n" % (fmt % args))

    # ---------------------------------------------------------- helpers
    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 2_000_000:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(n) or b"{}")

    def static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        full = os.path.abspath(os.path.join(WEB, path.lstrip("/")))
        if not full.startswith(WEB) or not os.path.isfile(full):
            return self.send_json({"error": "not found"}, 404)
        with open(full, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(full)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    # ---------------------------------------------------------- routes
    def do_GET(self):
        try:
            path = urlparse(self.path).path
            if not path.startswith("/api/"):
                return self.static(path)
            if path == "/api/version":
                return self.send_json({"version": web_version()})
            if path == "/api/meta":
                return self.send_json({"languages": runner.available_languages(), "ai": coach.config(),
                                       "problems": [summary(p) for p in problems.ordered()], "shop": SHOP})
            m = re.fullmatch(r"/api/problem/([\w.-]+)", path)
            if m:
                p = problems.get(m.group(1))
                return self.send_json(detail(p)) if p else self.send_json({"error": "no such problem"}, 404)
            if path == "/api/players":
                return self.send_json(store.players())
            m = re.fullmatch(r"/api/player/(\d+)/leetcode", path)
            if m:
                return self.send_json(store.lc_public(int(m.group(1))))
            m = re.fullmatch(r"/api/player/(\d+)", path)
            if m:
                q = dict(x.split("=", 1) for x in (urlparse(self.path).query or "").split("&") if "=" in x)
                today = q.get("day") if valid_day(q.get("day")) else __import__("datetime").date.today().isoformat()
                return self.send_json(store.state(int(m.group(1)), today, [summary(p) for p in problems.ordered()]))
            self.send_json({"error": "not found"}, 404)
        except KeyError as e:
            self.send_json({"error": str(e)}, 404)
        except Exception as e:
            traceback.print_exc()
            self.send_json({"error": str(e)}, 500)

    def do_POST(self):
        try:
            path = urlparse(self.path).path
            data = self.body()
            if path == "/api/players":
                pid = store.create_player(data.get("name"))
                return self.send_json({"id": pid})
            m = re.fullmatch(r"/api/player/(\d+)/(\w+)", path)
            if not m:
                return self.send_json({"error": "not found"}, 404)
            pid, action = int(m.group(1)), m.group(2)
            if action == "state":
                store.save_state(pid, data.get("state") or {})
                return self.send_json({"ok": True})
            if action == "draft":
                store.save_draft(pid, str(data["problem"]), str(data["lang"]), str(data.get("code", "")))
                return self.send_json({"ok": True})
            if action == "buy":
                store.buy(pid, data.get("item"))
                return self.send_json({"ok": True})
            if action == "cab":
                store.spend(pid, 50, "a cab")
                return self.send_json({"ok": True})
            if action == "run":
                return self.run_code(pid, data)
            if action == "coach":
                return self.coach(pid, data)
            if action == "debug":
                return self.debug_run(pid, data)
            if action == "leetcode":
                return self.leetcode_action(pid, data)
            self.send_json({"error": "not found"}, 404)
        except (ValueError, TypeError_) as e:
            self.send_json({"error": str(e)}, 400)
        except KeyError as e:
            self.send_json({"error": "missing/unknown: %s" % e}, 400)
        except Exception as e:
            traceback.print_exc()
            self.send_json({"error": str(e)}, 500)

    def run_code(self, pid, data):
        p = problems.get(data.get("problem"))
        if not p:
            return self.send_json({"error": "no such problem"}, 404)
        lang, code, mode = data.get("lang"), data.get("code", ""), data.get("mode", "run")
        today = data.get("day") if valid_day(data.get("day")) else __import__("datetime").date.today().isoformat()
        n_examples = p.get("examples", min(3, len(p["tests"])))
        if mode == "submit":
            cases = p["tests"]
        elif mode == "custom":
            fn = FnSpec(p["function"])
            cases = []
            for args in data.get("custom") or []:
                fn.check_args(args)
                cases.append({"args": args})
            if not cases:
                raise ValueError("Add at least one custom test")
            cases = cases[:20]
        else:
            cases = p["tests"][:n_examples]
        store.save_draft(pid, p["id"], lang, code)
        with run_slots:
            result = runner.run(p, lang, code, cases)
        if mode == "submit":
            # never leak hidden test data beyond the first failure
            shown = []
            for i, r in enumerate(result.get("results", [])):
                hidden = i >= n_examples
                if r["status"] == "pass":
                    shown.append({"status": "pass", "ms": r.get("ms"), "hidden": hidden} if hidden else {**r, "hidden": False})
                else:
                    shown.append({**r, "hidden": hidden})
            result["results"] = shown
            if result["status"] != "error":
                result["reward"] = store.record(pid, p, lang, code, result, today,
                                                [summary(x) for x in problems.ordered()])
            if result["status"] == "accepted":
                acct = store.lc_account(pid)
                if acct and acct["auto"] and not acct["expired"]:
                    lc_sync.enqueue(pid, p["id"], lang)
                    result["leetcode"] = "queued"
        self.send_json(result)


def _coach(self, pid, data):
    cfg = coach.config()
    if not cfg["enabled"]:
        return self.send_json({"error": "The AI coach isn't set up yet.", "setup": True}, 503)
    p = problems.get(data.get("problem"))
    if not p:
        return self.send_json({"error": "no such problem"}, 404)
    lang = data.get("lang")
    lang_name = next((l["name"] for l in runner.available_languages() if l["id"] == lang), lang or "unknown")
    state = store.state(pid, __import__("datetime").date.today().isoformat(), [])
    solved = [next((l["name"] for l in runner.available_languages() if l["id"] == x), x)
              for x in (state["solved"].get(p["id"], {}).get("langs") or {})]
    try:
        messages = coach.clean_messages(data.get("messages"))
    except coach.CoachError as e:
        return self.send_json({"error": str(e)}, 400)
    system = coach.SYSTEM.replace("{context}", coach.build_context(p, lang_name, str(data.get("code", "")), data.get("results"), solved))
    gen = coach.stream(cfg, system, messages)
    try:
        first = next(gen, "")
    except coach.CoachError as e:
        return self.send_json({"error": str(e)}, 502)
    self.send_response(200)
    self.send_header("Content-Type", "text/plain; charset=utf-8")
    self.send_header("Cache-Control", "no-store")
    self.send_header("X-Accel-Buffering", "no")
    self.end_headers()
    try:
        if first:
            self.wfile.write(first.encode()); self.wfile.flush()
        for chunk in gen:
            self.wfile.write(chunk.encode()); self.wfile.flush()
    except coach.CoachError as e:
        self.wfile.write(("\n\n\x1eERR " + str(e)).encode()); self.wfile.flush()
    except (BrokenPipeError, ConnectionResetError):
        pass


Handler.coach = _coach


def _debug_run(self, pid, data):
    p = problems.get(data.get("problem"))
    if not p:
        return self.send_json({"error": "no such problem"}, 404)
    lang, code = data.get("lang"), str(data.get("code", ""))
    n_examples = p.get("examples", min(3, len(p["tests"])))
    if data.get("case") is not None:
        k = int(data["case"])
        if not 0 <= k < n_examples:
            return self.send_json({"error": "Pick one of the examples or use custom input."}, 400)
        args, expected, has_expected = p["tests"][k]["args"], p["tests"][k]["expected"], True
    else:
        args, expected, has_expected = data.get("args"), None, False
    store.save_draft(pid, p["id"], lang, code)
    try:
        with run_slots:
            result = debugger.debug(p, lang, code, args, expected, has_expected)
    except debugger.DebugError as e:
        return self.send_json({"error": str(e)}, 400)
    self.send_json(result)


Handler.debug_run = _debug_run


def _leetcode_action(self, pid, data):
    op = data.get("op")
    if op == "link":
        session, csrf = str(data.get("session") or "").strip(), str(data.get("csrf") or "").strip()
        if not session or not csrf:
            return self.send_json({"error": "Paste both cookies: LEETCODE_SESSION and csrftoken."}, 400)
        try:
            who = leetcode.Client(session, csrf).whoami()
        except leetcode.LeetCodeError as e:
            return self.send_json({"error": str(e)}, 400)
        store.lc_link(pid, session, csrf, who["username"], who["premium"])
        lc_sync.wake.set()
    elif op == "unlink":
        store.lc_unlink(pid)
    elif op == "auto":
        store.lc_set_auto(pid, bool(data.get("on")))
    elif op == "sync":
        if not store.lc_account(pid):
            return self.send_json({"error": "Link your LeetCode account first."}, 400)
        only = data.get("problem")
        for problem_id, lang in store.lc_backlog(pid):
            if only is None or only == problem_id:
                lc_sync.enqueue(pid, problem_id, lang)
    else:
        return self.send_json({"error": "unknown LeetCode action"}, 400)
    self.send_json(store.lc_public(pid))


Handler.leetcode_action = _leetcode_action


def _files(*dirs, exts=(".py",)):
    out = {}
    for d in dirs:
        for root, _, names in os.walk(d):
            for n in names:
                if n.endswith(exts):
                    path = os.path.join(root, n)
                    try:
                        out[path] = os.path.getmtime(path)
                    except OSError:
                        pass
    return out


def web_version():
    """Changes whenever any game file changes; the browser polls it to hot-reload."""
    files = _files(WEB, exts=(".js", ".css", ".html", ".woff"))
    return "%d-%d" % (len(files), int(max(files.values(), default=0) * 1000))


def _watch_server():
    """Restart this process when server code changes (HEIST_RELOAD=1)."""
    here = os.path.dirname(os.path.abspath(__file__))
    before = _files(here)
    while True:
        time.sleep(1)
        now = _files(here)
        if now != before:
            time.sleep(0.3)   # let a git pull finish writing
            print("server code changed, restarting...", flush=True)
            os.execv(sys.executable, [sys.executable] + sys.argv)


def main():
    port = int(os.environ.get("PORT", "8080"))
    host = os.environ.get("HOST", "0.0.0.0")
    langs = ", ".join("%s%s" % (l["name"], "" if l["available"] else " (missing)") for l in runner.available_languages())
    ai = coach.config()
    print("Heist City on http://localhost:%d  |  %d problems  |  %s" % (port, len(problems.all()), langs), flush=True)
    print("AI coach: %s" % ("%s (%s)" % (ai["provider"], ai["model"]) if ai["enabled"] else "off (set ANTHROPIC_API_KEY to enable)"), flush=True)
    if os.environ.get("HEIST_RELOAD") == "1":
        threading.Thread(target=_watch_server, daemon=True).start()
        print("Hot reload: on", flush=True)
    lc_sync.start()
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
