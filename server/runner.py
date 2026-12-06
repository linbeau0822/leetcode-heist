"""Compile + run user code against test cases and grade the results."""
import json
import math
import os
import re
import resource
import shutil
import signal
import subprocess
import tempfile
import time

from langs import LANGS
from typesys import FnSpec, contains_double

COMPILE_TIMEOUT = int(os.environ.get("HEIST_COMPILE_TIMEOUT", "90"))
RUN_TIMEOUT = float(os.environ.get("HEIST_RUN_TIMEOUT", "10"))
MAX_OUTPUT = 4 * 1024 * 1024
MAX_STDOUT_PER_TEST = 8000
CACHE = os.environ.get("HEIST_CACHE", os.path.join(tempfile.gettempdir(), "heist-cache"))

MARK = re.compile(r"\x1e(BEGIN|END|ERR) (\d+)(?: ([^\n]*))?\n?")


def _env():
    env = dict(os.environ)
    os.makedirs(CACHE, exist_ok=True)
    env.update({
        "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
        "GOCACHE": os.path.join(CACHE, "go-build"), "GOPATH": os.path.join(CACHE, "gopath"),
        "GOTOOLCHAIN": "local", "GOFLAGS": "-buildvcs=false", "GO111MODULE": "off",
        "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
    })
    env.pop("JAVA_TOOL_OPTIONS", None)
    return env


def _big_stack():
    os.setsid()
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        want = 512 * 1024 * 1024
        if hard != resource.RLIM_INFINITY:
            want = min(want, hard)
        resource.setrlimit(resource.RLIMIT_STACK, (want, hard))
    except (ValueError, OSError):
        pass


def _exec(cmd, cwd, timeout):
    """Run a command, return (returncode, stdout, stderr, timed_out, seconds)."""
    out_path, err_path = os.path.join(cwd, ".stdout"), os.path.join(cwd, ".stderr")
    t0 = time.time()
    with open(out_path, "wb") as fo, open(err_path, "wb") as fe:
        p = subprocess.Popen(cmd, cwd=cwd, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL,
                             env=_env(), preexec_fn=_big_stack)
        timed_out = False
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
    secs = time.time() - t0

    def rd(path):
        with open(path, "rb") as f:
            data = f.read(MAX_OUTPUT)
        return data.decode("utf-8", "replace")
    return p.returncode, rd(out_path), rd(err_path), timed_out, secs


def _signal_name(rc):
    if rc is not None and rc < 0:
        try:
            return signal.Signals(-rc).name
        except ValueError:
            return "signal %d" % -rc
    return None


def parse_output(stdout, n):
    res = [{"state": "notrun", "stdout": ""} for _ in range(n)]
    cur, pos = None, 0
    for m in MARK.finditer(stdout):
        if cur is not None:
            res[cur]["stdout"] += stdout[pos:m.start()]
        kind, i, payload = m.group(1), int(m.group(2)), m.group(3) or ""
        pos = m.end()
        if i >= n:
            cur = None
            continue
        if kind == "BEGIN":
            cur = i
            res[i]["state"] = "started"
        elif kind == "END":
            ms, _, js = payload.partition(" ")
            res[i]["state"] = "done"
            try:
                res[i]["ms"] = float(ms)
            except ValueError:
                res[i]["ms"] = None
            try:
                res[i]["got"] = json.loads(js)
                res[i]["got_raw"] = js
            except ValueError:
                res[i]["state"] = "error"
                res[i]["error"] = "Could not serialize the returned value: %s" % js[:500]
            cur = None
        else:
            res[i]["state"] = "error"
            try:
                res[i]["error"] = json.loads(payload)
            except ValueError:
                res[i]["error"] = payload
            cur = None
    if cur is not None:
        res[cur]["stdout"] += stdout[pos:]
    for r in res:
        if len(r["stdout"]) > MAX_STDOUT_PER_TEST:
            r["stdout"] = r["stdout"][:MAX_STDOUT_PER_TEST] + "\n... (output truncated)"
    return res


# ------------------------------------------------------------- comparison

def _eq(e, g, tol):
    if isinstance(e, bool) or isinstance(g, bool):
        return isinstance(e, bool) and isinstance(g, bool) and e == g
    if isinstance(e, (int, float)) and isinstance(g, (int, float)):
        if tol:
            return math.isclose(e, g, rel_tol=tol, abs_tol=tol)
        return e == g
    if isinstance(e, list) and isinstance(g, list):
        return len(e) == len(g) and all(_eq(a, b, tol) for a, b in zip(e, g))
    return e == g


def _key(x):
    return json.dumps(x, sort_keys=True)


def _deep_sort(x):
    if isinstance(x, list):
        return sorted((_deep_sort(y) for y in x), key=_key)
    return x


def _is_pal(x):
    return isinstance(x, str) and x == x[::-1]


# Problems with several right answers name a checker: f(args, expected, got) -> bool
CHECKERS = {
    # any palindromic substring of s with the maximum length
    "longest_palindrome": lambda args, exp, got: _is_pal(got) and len(got) == len(exp) and got in args[0],
}


def compare(expected, got, mode="exact", tol=None):
    if mode == "unordered" and isinstance(expected, list) and isinstance(got, list):
        expected, got = sorted(expected, key=_key), sorted(got, key=_key)
    elif mode == "unordered_deep":
        expected, got = _deep_sort(expected), _deep_sort(got)
    elif mode == "unordered_inner" and isinstance(expected, list) and isinstance(got, list):
        expected = [sorted(x, key=_key) if isinstance(x, list) else x for x in expected]
        got = [sorted(x, key=_key) if isinstance(x, list) else x for x in got]
    return _eq(expected, got, tol)


# ----------------------------------------------------------------- runner

def available_languages():
    return [{"id": l.id, "name": l.name, "ext": l.ext, "available": l.available()} for l in LANGS.values()]


def starters(problem):
    fn = FnSpec(problem["function"])
    return {lid: l.starter(fn) for lid, l in LANGS.items() if l.supports(fn)}


def grade(problem, args, expected, got):
    fn = FnSpec(problem["function"])
    chk = problem.get("checker")
    if chk:
        return CHECKERS[chk](args, expected, got)
    tol = problem.get("tolerance", 1e-5) if contains_double(fn.result_type) else None
    return compare(expected, got, problem.get("compare", "exact"), tol)


def run(problem, lang_id, code, cases):
    """cases: list of {"args": [...], "expected": <json> (optional)}.

    Returns {"status": accepted|wrong_answer|runtime_error|time_limit|compile_error|ran|error,
             "compile_output", "results": [...], "passed", "total", "time"}.
    """
    lang = LANGS.get(lang_id)
    if lang is None:
        return {"status": "error", "message": "Unknown language %r" % lang_id}
    if not lang.available():
        return {"status": "error", "message": "%s is not installed in this environment." % lang.name}
    fn = FnSpec(problem["function"])
    if not lang.supports(fn):
        return {"status": "error", "message": "%s isn't available for this problem." % lang.name}
    for c in cases:
        fn.check_args(c["args"])
    try:
        prog = lang.build(fn, code, [c["args"] for c in cases])
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    tol = problem.get("tolerance", 1e-5) if contains_double(fn.result_type) else None
    mode = problem.get("compare", "exact")
    tmp = tempfile.mkdtemp(prefix="heist-")
    try:
        for name, src in prog.files.items():
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                f.write(src)

        def clean(s):
            return prog.fixer(s.replace(tmp + "/", "").replace(tmp, ""))

        compile_secs = 0.0
        if prog.compile:
            rc, out, err, to, compile_secs = _exec(prog.compile, tmp, COMPILE_TIMEOUT)
            if to:
                return {"status": "compile_error", "compile_output": "Compilation timed out after %ds." % COMPILE_TIMEOUT,
                        "results": [], "passed": 0, "total": len(cases)}
            if rc != 0:
                return {"status": "compile_error", "compile_output": clean((err + "\n" + out).strip())[:20000],
                        "results": [], "passed": 0, "total": len(cases)}

        rc, out, err, to, secs = _exec(prog.run, tmp, RUN_TIMEOUT)
        parsed = parse_output(out, len(cases))
        stderr = clean(err).strip()
        results, passed, status = [], 0, None
        for c, p in zip(cases, parsed):
            r = {"args": c["args"], "stdout": clean(p["stdout"]), "ms": p.get("ms")}
            if "expected" in c:
                r["expected"] = c["expected"]
            if p["state"] == "done":
                r["got"] = p["got"]
                if "expected" not in c:
                    r["status"] = "ran"
                elif (CHECKERS[problem["checker"]](c["args"], c["expected"], p["got"]) if problem.get("checker")
                      else compare(c["expected"], p["got"], mode, tol)):
                    r["status"] = "pass"
                    passed += 1
                else:
                    r["status"] = "fail"
            elif p["state"] == "error":
                r["status"] = "error"
                r["error"] = clean(str(p.get("error", "")))[:6000]
            elif p["state"] == "started":
                if to:
                    r["status"] = "timeout"
                    r["error"] = "Time limit exceeded (%.0fs for all tests)." % RUN_TIMEOUT
                else:
                    r["status"] = "error"
                    sig = _signal_name(rc)
                    msg = "Process crashed" + (" (%s)" % sig if sig else " (exit code %s)" % rc)
                    if sig == "SIGSEGV":
                        msg += " - likely a null pointer, out-of-bounds access, or stack overflow"
                    r["error"] = msg + (".\n" + stderr[-4000:] if stderr else ".")
            else:
                r["status"] = "notrun"
            results.append(r)
        sts = [r["status"] for r in results]
        if "timeout" in sts:
            status = "time_limit"
        elif "error" in sts:
            status = "runtime_error"
        elif "fail" in sts:
            status = "wrong_answer"
        elif "notrun" in sts:
            status = "runtime_error"
            if not any(r.get("error") for r in results):
                for r in results:
                    if r["status"] == "notrun":
                        r["error"] = "Did not run." + ("\n" + stderr[-4000:] if stderr else "")
                        break
        elif all(s == "ran" for s in sts):
            status = "ran"
        else:
            status = "accepted"
        return {"status": status, "results": results, "passed": passed, "total": len(cases),
                "stderr": stderr[-4000:] if status != "accepted" else "",
                "time": round(secs, 3), "compile_time": round(compile_secs, 3)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
