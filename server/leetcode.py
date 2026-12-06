"""Mirror cracked vaults to leetcode.com by submitting the same code with the player's own LeetCode session.

LeetCode has no official API, so this uses the endpoints its website uses:
  POST /graphql                          userStatus { isSignedIn username isPremium }, question(titleSlug) { questionId }
  POST /problems/<slug>/submit/          {"lang", "question_id", "typed_code"} -> {"submission_id"}
  GET  /submissions/detail/<id>/check/   poll until "state" == "SUCCESS"

Submissions go through one background queue (persisted in SQLite, so restarts don't lose it), spaced out so
LeetCode doesn't rate-limit the account.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request

BASE = os.environ.get("HEIST_LEETCODE_URL", "https://leetcode.com").rstrip("/")
SPACING = float(os.environ.get("HEIST_LEETCODE_SPACING", "8"))     # seconds between submissions
KEEPALIVE = float(os.environ.get("HEIST_LEETCODE_KEEPALIVE", str(6 * 3600)))   # check sessions this often
MAX_TRIES = 8                                                        # transient failures before giving up
BACKOFF = float(os.environ.get("HEIST_LEETCODE_BACKOFF", "30"))      # first retry delay, doubles each time
POLL_TIMEOUT = float(os.environ.get("HEIST_LEETCODE_POLL", "120"))
LANG = {"python": "python3", "javascript": "javascript", "java": "java", "kotlin": "kotlin",
        "cpp": "cpp", "go": "golang", "rust": "rust"}
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")


class LeetCodeError(Exception):
    pass


class AuthError(LeetCodeError):
    pass


class RateLimited(LeetCodeError):
    pass


class Client:
    def __init__(self, session, csrf, base=BASE):
        self.session, self.csrf, self.base = session.strip(), csrf.strip(), base
        self.refreshed = False   # LeetCode handed us newer cookies (kept so the session lives longer)
        self._qid = {}

    def _take_cookies(self, headers):
        for h in headers.get_all("Set-Cookie") or []:
            name, _, rest = h.partition("=")
            value = rest.split(";", 1)[0].strip().strip('"')
            if not value or "max-age=0" in h.lower():
                continue
            if name.strip() == "LEETCODE_SESSION" and value != self.session:
                self.session, self.refreshed = value, True
            elif name.strip() == "csrftoken" and value != self.csrf:
                self.csrf, self.refreshed = value, True

    def _req(self, method, path, body=None, referer=None, timeout=25):
        headers = {
            "Cookie": "LEETCODE_SESSION=%s; csrftoken=%s" % (self.session, self.csrf),
            "x-csrftoken": self.csrf, "Referer": referer or self.base + "/", "Origin": self.base,
            "User-Agent": UA, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                self._take_cookies(r.headers)
        except urllib.error.HTTPError as e:
            text = e.read()[:300].decode("utf-8", "replace")
            if e.code in (401, 403):
                raise AuthError("LeetCode refused the session (HTTP %d). The cookie may have expired: link LeetCode again." % e.code)
            if e.code == 429:
                raise RateLimited("LeetCode is rate-limiting submissions")
            raise LeetCodeError("LeetCode answered HTTP %d: %s" % (e.code, text.strip()[:200]))
        except (urllib.error.URLError, OSError) as e:
            raise LeetCodeError("Couldn't reach LeetCode: %s" % getattr(e, "reason", e))
        try:
            return json.loads(raw or b"{}")
        except ValueError:
            raise LeetCodeError("LeetCode sent something that isn't JSON (a login or captcha page?)")

    def graphql(self, query, variables=None, referer=None):
        r = self._req("POST", "/graphql/", {"query": query, "variables": variables or {}}, referer)
        if r.get("errors"):
            raise LeetCodeError("LeetCode: %s" % r["errors"][0].get("message", r["errors"][0]))
        return r.get("data") or {}

    def whoami(self):
        st = self.graphql("query { userStatus { isSignedIn username isPremium } }").get("userStatus") or {}
        if not st.get("isSignedIn"):
            raise AuthError("Those cookies aren't signed in to LeetCode. Copy them again while logged in.")
        return {"username": st.get("username"), "premium": bool(st.get("isPremium"))}

    def question_id(self, slug):
        if slug not in self._qid:
            q = self.graphql("query q($titleSlug: String!) { question(titleSlug: $titleSlug) { questionId isPaidOnly } }",
                             {"titleSlug": slug}).get("question")
            if not q:
                raise LeetCodeError("LeetCode has no problem called %r" % slug)
            self._qid[slug] = q["questionId"]
        return self._qid[slug]

    def submit(self, slug, lang, code):
        if lang not in LANG:
            raise LeetCodeError("No LeetCode language for %s" % lang)
        ref = "%s/problems/%s/" % (self.base, slug)
        r = self._req("POST", "/problems/%s/submit/" % slug,
                      {"lang": LANG[lang], "question_id": self.question_id(slug), "typed_code": code}, ref)
        sid = r.get("submission_id")
        if not sid:
            raise LeetCodeError(r.get("error") or "LeetCode didn't accept the submission: %s" % json.dumps(r)[:200])
        deadline = time.time() + POLL_TIMEOUT
        while True:
            time.sleep(1.5)
            c = self._req("GET", "/submissions/detail/%s/check/" % sid, referer=ref)
            if c.get("state") == "SUCCESS":
                break
            if time.time() > deadline:
                raise LeetCodeError("LeetCode was still judging after %ds" % POLL_TIMEOUT)
        msg = c.get("status_msg") or "Unknown"
        out = {"submission_id": str(sid), "accepted": c.get("status_code") == 10, "status": msg}
        if out["accepted"]:
            bits = [msg]
            if c.get("status_runtime"):
                bits.append(c["status_runtime"])
            if c.get("runtime_percentile") is not None:
                bits.append("beats %.0f%%" % c["runtime_percentile"])
            out["message"] = " · ".join(bits)
        else:
            detail = c.get("compile_error") or c.get("full_runtime_error") or c.get("runtime_error") or ""
            if c.get("total_testcases"):
                msg += " (%s/%s tests)" % (c.get("total_correct", 0), c["total_testcases"])
            out["message"] = (msg + ("\n" + detail.strip()[:600] if detail else ""))
        return out


class Syncer:
    """Background worker that drains the queued rows of the lc_sync table one at a time.

    Nothing is ever dropped: a solve made while LeetCode isn't connected (or the session expired) waits in the
    table and goes up as soon as the player connects again; network hiccups are retried with backoff.
    """

    def __init__(self, store, get_problem):
        self.store, self.get_problem = store, get_problem
        self.wake = threading.Event()
        self.thread = None
        self.tries = {}
        self.last_keepalive = 0.0

    def start(self):
        if self.thread is None:
            self.store.lc_requeue_stuck()
            self.thread = threading.Thread(target=self._loop, daemon=True, name="leetcode-sync")
            self.thread.start()

    def record_crack(self, pid, problem_id, lang):
        """Every accepted crack goes to LeetCode: now if connected, otherwise once the player connects."""
        if self.store.lc_ready(pid):
            self.store.lc_set(pid, problem_id, lang, "queued", "Waiting to submit")
            self.wake.set()
            return "queued"
        self.store.lc_set(pid, problem_id, lang, "waiting", "Syncs as soon as you connect LeetCode")
        return "waiting"

    def queue_all(self, pid):
        self.store.lc_queue_all(pid)
        self.wake.set()

    def check(self, pid):
        """Validate the stored session (on login). Returns 'ok', 'expired', 'unlinked' or 'unreachable'."""
        acct = self.store.lc_account(pid)
        if not acct:
            return "unlinked"
        c = Client(acct["session"], acct["csrf"])
        try:
            who = c.whoami()
        except AuthError:
            self.store.lc_mark_expired(pid)
            return "expired"
        except LeetCodeError:
            return "unreachable"
        finally:
            if c.refreshed:
                self.store.lc_update_cookies(pid, c.session, c.csrf)
        self.store.lc_link(pid, c.session, c.csrf, who["username"], who["premium"])
        self.queue_all(pid)
        return "ok"

    def _loop(self):
        last = 0.0
        while True:
            if time.time() - self.last_keepalive > KEEPALIVE:
                self.last_keepalive = time.time()
                for pid in self.store.lc_active_players():
                    try:
                        self.check(pid)    # keeps cookies fresh and notices expiry before the next solve
                    except Exception:
                        pass
            job = self.store.lc_next()
            if job is None:
                self.wake.wait(min(30, self.store.lc_next_due() or 30))
                self.wake.clear()
                continue
            wait = SPACING - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
            last = time.time()
            self._process(*job)

    def _retry(self, pid, problem_id, lang, why):
        k = (pid, problem_id)
        self.tries[k] = self.tries.get(k, 0) + 1
        if self.tries[k] >= MAX_TRIES:
            self.tries.pop(k, None)
            return self.store.lc_set(pid, problem_id, lang, "error", why)
        delay = min(3600, BACKOFF * 2 ** (self.tries[k] - 1))
        self.store.lc_set(pid, problem_id, lang, "queued", "%s; trying again in %d min" % (why, max(1, round(delay / 60))),
                          at=time.time() + delay)

    def _process(self, pid, problem_id, lang):
        acct = self.store.lc_account(pid)
        p = self.get_problem(problem_id)
        if not acct or acct["expired"]:
            return self.store.lc_set(pid, problem_id, lang, "waiting", "Syncs as soon as you connect LeetCode")
        if not p:
            return self.store.lc_set(pid, problem_id, lang, "error", "Unknown problem")
        if p.get("premium") and not acct["premium"]:
            return self.store.lc_set(pid, problem_id, lang, "skipped", "LeetCode Premium problem (free on NeetCode)")
        code = self.store.lc_code(pid, problem_id, lang)
        if code is None:
            return self.store.lc_set(pid, problem_id, lang, "error", "No saved solution in that language")
        self.store.lc_set(pid, problem_id, lang, "submitting", "Judging on LeetCode...")
        c = Client(acct["session"], acct["csrf"])
        try:
            r = c.submit(p.get("leetcode", problem_id), lang, code)
            self.tries.pop((pid, problem_id), None)
            self.store.lc_set(pid, problem_id, lang, "accepted" if r["accepted"] else "rejected", r["message"], r["submission_id"])
        except RateLimited as e:
            self._retry(pid, problem_id, lang, str(e))
        except AuthError:
            self.store.lc_set(pid, problem_id, lang, "waiting", "LeetCode session expired: syncs when you log in again")
            self.store.lc_mark_expired(pid)
        except LeetCodeError as e:
            self._retry(pid, problem_id, lang, str(e))
        except Exception as e:   # never kill the worker
            self._retry(pid, problem_id, lang, "Sync failed: %s" % e)
        finally:
            if c.refreshed:
                self.store.lc_update_cookies(pid, c.session, c.csrf)
