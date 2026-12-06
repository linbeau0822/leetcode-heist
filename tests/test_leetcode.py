"""LeetCode sync against a fake leetcode.com (same endpoints and payload shapes).

    python3 tests/test_leetcode.py
"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from neetcode_solutions import PY  # noqa: E402
from reference_solutions import SOLUTIONS  # noqa: E402

SUBMITS = []          # what the fake LeetCode received
CHECKS = {}           # submission id -> times polled
STATE = {"forbid": False, "fail_once": False, "signed_out": False}
SEEN_SESSIONS = []
QIDS = {"two-sum": "1", "valid-parentheses": "20", "contains-duplicate": "217", "meeting-rooms": "252", "climbing-stairs": "70"}


class FakeLC(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def cookies(self):
        return dict(x.strip().split("=", 1) for x in self.headers.get("Cookie", "").split(";") if "=" in x)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        ck = self.cookies()
        if self.headers.get("x-csrftoken") != ck.get("csrftoken"):
            return self.reply({"detail": "CSRF"}, 403)
        if self.path == "/graphql/":
            if "userStatus" in body["query"]:
                ok = ck.get("LEETCODE_SESSION", "").startswith("good-session") and not STATE["signed_out"]
                b = json.dumps({"data": {"userStatus": {"isSignedIn": ok, "username": "heister" if ok else None, "isPremium": False}}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                if ok:   # LeetCode hands back a refreshed session
                    self.send_header("Set-Cookie", "LEETCODE_SESSION=good-session-2; Path=/; HttpOnly")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                return self.wfile.write(b)
            slug = body["variables"]["titleSlug"]
            return self.reply({"data": {"question": {"questionId": QIDS[slug], "isPaidOnly": slug == "meeting-rooms"} if slug in QIDS else None}})
        m = re.fullmatch(r"/problems/([\w-]+)/submit/", self.path)
        if m:
            SEEN_SESSIONS.append(ck.get("LEETCODE_SESSION"))
            if STATE["forbid"]:
                return self.reply({"detail": "nope"}, 403)
            if STATE["fail_once"]:
                STATE["fail_once"] = False
                return self.reply({"detail": "upstream hiccup"}, 502)
            SUBMITS.append({"slug": m.group(1), "referer": self.headers.get("Referer"), **body})
            return self.reply({"submission_id": 1000 + len(SUBMITS)})
        self.reply({}, 404)

    def do_GET(self):
        m = re.fullmatch(r"/submissions/detail/(\d+)/check/", self.path)
        if not m:
            return self.reply({}, 404)
        sid = int(m.group(1))
        CHECKS[sid] = CHECKS.get(sid, 0) + 1
        if CHECKS[sid] == 1:
            return self.reply({"state": "STARTED"})
        sub = SUBMITS[sid - 1001]
        if "WRONG" in sub["typed_code"]:
            return self.reply({"state": "SUCCESS", "status_code": 11, "status_msg": "Wrong Answer", "total_correct": 3, "total_testcases": 63})
        return self.reply({"state": "SUCCESS", "status_code": 10, "status_msg": "Accepted", "status_runtime": "4 ms", "runtime_percentile": 91.2})


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def call(base, path, body=None):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def main():
    lc = ThreadingHTTPServer(("127.0.0.1", 0), FakeLC)
    threading.Thread(target=lc.serve_forever, daemon=True).start()
    port = free_port()
    tmp = tempfile.mkdtemp()
    env = dict(os.environ, PORT=str(port), HEIST_DB=os.path.join(tmp, "t.db"), HEIST_QUIET="1",
               HEIST_LEETCODE_URL="http://127.0.0.1:%d" % lc.server_address[1], HEIST_LEETCODE_SPACING="0.1",
               HEIST_LEETCODE_BACKOFF="1")
    srv = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "server", "app.py")], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    base = "http://127.0.0.1:%d" % port
    fails = 0

    def check(name, ok, extra=""):
        nonlocal fails
        fails += not ok
        print("%s  %s %s" % ("PASS" if ok else "FAIL", name, extra if not ok else ""))

    try:
        for _ in range(50):
            try:
                call(base, "/api/version"); break
            except OSError:
                time.sleep(0.1)
        _, r = call(base, "/api/players", {"name": "lc-tester"})
        pid = r["id"]
        P = "/api/player/%d" % pid

        def submit(problem, lang, code):
            return call(base, P + "/run", {"problem": problem, "lang": lang, "code": code, "mode": "submit"})[1]

        def wait_for(problem, statuses=("accepted", "rejected", "error", "skipped"), secs=20):
            t0 = time.time()
            while time.time() - t0 < secs:
                st = call(base, P + "/leetcode")[1]["sync"].get(problem)
                if st and st["status"] in statuses:
                    return st
                time.sleep(0.2)
            return call(base, P + "/leetcode")[1]["sync"].get(problem)

        # solved before connecting: kept as "waiting", nothing is sent yet
        r = submit("two-sum", "python", SOLUTIONS["two-sum"]["python"])
        check("crack before connecting waits for LeetCode", r["status"] == "accepted" and r.get("leetcode") == "waiting" and not SUBMITS, r.get("leetcode"))
        submit("meeting-rooms", "python", PY["meeting-rooms"])
        _, r = call(base, P + "/leetcode", {"op": "check"})
        check("login check on an unlinked player", r["check"] == "unlinked" and not r["linked"], r)

        code, r = call(base, P + "/leetcode", {"op": "link", "session": "bad", "csrf": "tok"})
        check("wrong cookies are refused", code == 400 and "signed in" in r["error"], r)
        code, r = call(base, P + "/leetcode", {"op": "link", "session": "good-session", "csrf": "tok"})
        check("connect shows the LeetCode username", code == 200 and r["linked"] and r["username"] == "heister", r)
        check("cookies never reach the browser", "good-session" not in json.dumps(r) and "tok" not in json.dumps(r))
        st = wait_for("two-sum")
        check("earlier crack syncs right after connecting", st and st["status"] == "accepted", st)
        check("refreshed session cookie is kept and used", SEEN_SESSIONS and SEEN_SESSIONS[-1] == "good-session-2", SEEN_SESSIONS)
        st = wait_for("meeting-rooms")
        check("premium problem skipped without Premium", st and st["status"] == "skipped", st)

        # every crack while connected goes up
        r = submit("valid-parentheses", "javascript", SOLUTIONS["valid-parentheses"]["javascript"])
        check("crack is queued for LeetCode", r.get("leetcode") == "queued", r.get("leetcode"))
        st = wait_for("valid-parentheses")
        check("synced crack is accepted on LeetCode", st and st["status"] == "accepted" and "4 ms" in st["message"], st)
        sub = next(s for s in SUBMITS if s["slug"] == "valid-parentheses")
        check("same code, LeetCode language and question id",
              sub["typed_code"] == SOLUTIONS["valid-parentheses"]["javascript"] and sub["lang"] == "javascript" and sub["question_id"] == "20", sub)
        check("python goes up as python3", any(s["slug"] == "two-sum" and s["lang"] == "python3" for s in SUBMITS))

        # LeetCode's own verdict is reported
        wrong = PY["contains-duplicate"].replace("return", "# WRONG\n        return", 1)
        submit("contains-duplicate", "python", wrong)
        st = wait_for("contains-duplicate")
        check("LeetCode rejection is shown", st and st["status"] == "rejected" and "3/63" in st["message"], st)

        # a network hiccup is retried, not dropped
        STATE["fail_once"] = True
        submit("climbing-stairs", "python", "class Solution:\n    def climbStairs(self, n: int) -> int:\n        a, b = 1, 1\n        for _ in range(n):\n            a, b = b, a + b\n        return a\n")
        st = wait_for("climbing-stairs", ("accepted",))
        check("transient failure retried until accepted", st and st["status"] == "accepted", st)

        # session expires mid-sync: solves wait, nothing is lost
        STATE["forbid"] = True
        r = submit("contains-duplicate", "javascript", "var containsDuplicate = function(nums) { return new Set(nums).size !== nums.length; };")
        st = wait_for("contains-duplicate", ("waiting",))
        acct = call(base, P + "/leetcode")[1]
        check("expired session: solve waits, account flagged", st and st["status"] == "waiting" and acct["expired"], (st, acct))
        r = submit("valid-anagram", "python", PY["valid-anagram"])
        check("cracks while expired are kept", r.get("leetcode") == "waiting", r.get("leetcode"))
        STATE["forbid"], STATE["signed_out"] = False, True
        _, r = call(base, P + "/leetcode", {"op": "check"})
        check("login notices the expired session", r["check"] == "expired", r)
        STATE["signed_out"] = False
        QIDS["valid-anagram"] = "242"
        _, r = call(base, P + "/leetcode", {"op": "check"})
        check("login reconnects with a working session", r["check"] == "ok" and not r["expired"], r)
        a, b = wait_for("contains-duplicate", ("accepted",)), wait_for("valid-anagram", ("accepted",))
        check("everything that waited syncs after reconnecting", a and b and a["status"] == b["status"] == "accepted", (a, b))

        call(base, P + "/leetcode", {"op": "unlink"})
        check("disconnect", not call(base, P + "/leetcode")[1]["linked"])
    finally:
        srv.terminate()
        lc.shutdown()
    print("\n%s" % ("ALL GOOD" if not fails else "%d FAILURE(S)" % fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
