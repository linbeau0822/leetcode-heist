"""The LeetCode login extension, end to end in Chromium against a fake leetcode.com.

    pip install playwright && playwright install chromium
    python3 tests/test_extension.py
"""
import asyncio, json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    from playwright.async_api import async_playwright
except ImportError:
    print("SKIP  playwright isn't installed (pip install playwright && playwright install chromium)")
    sys.exit(0)
from http.server import ThreadingHTTPServer
import test_leetcode as T

GQL = []
class Fake(T.FakeLC):
    def do_POST(self):
        if self.path == "/graphql/":
            GQL.append(self.cookies().get("LEETCODE_SESSION"))
        return super().do_POST()
lc = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=lc.serve_forever, daemon=True).start()
_s = socket.socket(); _s.bind(("127.0.0.1", 0)); PORT = _s.getsockname()[1]; _s.close()
env = dict(os.environ, PORT=str(PORT), HEIST_DB=tempfile.mktemp(suffix=".db"), HEIST_QUIET="1",
           HEIST_LEETCODE_URL="http://127.0.0.1:%d" % lc.server_address[1], HEIST_LEETCODE_SPACING="0.3")
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "server", "app.py")], env=env, stdout=subprocess.DEVNULL)
time.sleep(1.5)
B = "http://localhost:%d" % PORT
EXT = os.path.abspath(os.path.join(HERE, "..", "extension"))
fails = 0
def check(name, ok, extra=""):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + str(extra)))

def get(path):
    return json.loads(urllib.request.urlopen(B + path).read())

async def main():
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(tempfile.mkdtemp(), headless=False,
            args=["--headless=new", "--disable-extensions-except=" + EXT, "--load-extension=" + EXT])
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(B); await pg.wait_for_timeout(800)
        check("extension detected on the game page (any port)", await pg.evaluate("() => document.documentElement.getAttribute('data-heist-lc')") == "1")
        await pg.fill("#new-name", "Beau"); await pg.press("#new-name", "Enter")
        await pg.wait_for_timeout(1200)
        check("not logged in to LeetCode: login screen offers one click", await pg.is_visible("#lc-step .lc-auto"))
        await pg.click("#lc-step .lc-auto")
        await pg.wait_for_timeout(1500)
        urls = [x.url for x in ctx.pages]
        # offline (no route to leetcode.com) the new tab shows Chrome's error page instead
        check("opens LeetCode's login page", any("leetcode.com/accounts/login" in u or u.startswith("chrome-error") for u in urls), urls)
        # the player logs in on leetcode.com -> browser gets the session cookies
        await ctx.add_cookies([
            {"name": "csrftoken", "value": "tok", "domain": ".leetcode.com", "path": "/", "secure": True},
            {"name": "LEETCODE_SESSION", "value": "good-session", "domain": ".leetcode.com", "path": "/", "secure": True}])
        for _ in range(30):
            await pg.wait_for_timeout(500)
            if not await pg.is_visible("#login"): break
        check("game connects and enters the city by itself", not await pg.is_visible("#login"))
        pid = await pg.evaluate("() => HeistCity.pid")
        lcs = get("/api/player/%d/leetcode" % pid)
        check("server linked to the LeetCode user", lcs["linked"] and lcs["username"] == "heister", lcs)
        await pg.wait_for_timeout(1500)
        check("login tab closed afterwards", not any("leetcode.com/accounts/login" in x.url for x in ctx.pages), [x.url for x in ctx.pages])

        # server lost the link (e.g. session expired there): next login reconnects silently
        urllib.request.urlopen(urllib.request.Request(B + "/api/player/%d/leetcode" % pid, json.dumps({"op": "unlink"}).encode(),
                                                      {"Content-Type": "application/json"}))
        await pg.goto(B); await pg.wait_for_timeout(800)
        await pg.click(".player-btn"); await pg.wait_for_timeout(2500)
        check("returning player reconnected with no prompt", not await pg.is_visible("#lc-step") and not await pg.is_visible("#login"))
        check("server linked again", get("/api/player/%d/leetcode" % pid)["linked"])

        # LeetCode renews the session in the browser -> the game gets it
        GQL.clear()
        await ctx.add_cookies([{"name": "LEETCODE_SESSION", "value": "good-session-renewed", "domain": ".leetcode.com", "path": "/", "secure": True}])
        await pg.wait_for_timeout(3000)
        check("renewed session pushed to the game", "good-session-renewed" in GQL, GQL)

        # disconnect stops the extension from logging back in
        await pg.evaluate("() => HeistCity.openSafehouse()"); await pg.wait_for_timeout(800)
        await pg.click("#lc-unlink"); await pg.wait_for_timeout(800)
        await ctx.add_cookies([{"name": "LEETCODE_SESSION", "value": "good-session-again", "domain": ".leetcode.com", "path": "/", "secure": True}])
        await pg.wait_for_timeout(2500)
        check("disconnect sticks", not get("/api/player/%d/leetcode" % pid)["linked"])
        check("no page errors", not errs, errs)
        await ctx.close()
try:
    asyncio.run(main())
finally:
    srv.terminate(); lc.shutdown()
print("\nALL GOOD" if not fails else "\n%d FAILURE(S)" % fails)
sys.exit(1 if fails else 0)
