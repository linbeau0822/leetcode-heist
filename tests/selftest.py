"""Runs reference solutions in every installed language and checks broken ones fail the right way.

    python3 tests/selftest.py            # all languages that are installed
    python3 tests/selftest.py go rust    # only these
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
sys.path.insert(0, HERE)

import runner  # noqa: E402
from langs import LANGS  # noqa: E402
from neetcode_solutions import BROKEN_NEW, MULTI, PY  # noqa: E402
from reference_solutions import BROKEN, SOLUTIONS  # noqa: E402

for _pid, _code in PY.items():
    SOLUTIONS.setdefault(_pid, {})["python"] = _code
for _pid, _sols in MULTI.items():
    SOLUTIONS.setdefault(_pid, {}).update(_sols)
BROKEN = BROKEN + BROKEN_NEW

PROBLEMS = os.path.join(HERE, "..", "problems")


def load(pid):
    with open(os.path.join(PROBLEMS, pid + ".json")) as f:
        return json.load(f)


def main():
    only = set(sys.argv[1:])
    langs = [l for l in LANGS.values() if (not only or l.id in only)]
    failures = 0
    for l in langs:
        if not l.available():
            print("SKIP  %-10s (not installed)" % l.id)
            continue
        for pid, sols in SOLUTIONS.items():
            if l.id not in sols:
                continue
            p = load(pid)
            # make sure starter code is generated without error too
            runner.starters(p)
            t0 = time.time()
            res = runner.run(p, l.id, sols[l.id], p["tests"])
            ok = res["status"] == "accepted"
            failures += not ok
            print("%s  %-10s %-32s %d/%d  %.1fs" % ("PASS" if ok else "FAIL", l.id, pid, res.get("passed", 0),
                                                   res.get("total", 0), time.time() - t0))
            if not ok:
                print(json.dumps({k: v for k, v in res.items() if k != "results"}, indent=1)[:3000])
                for r in res.get("results", []):
                    if r["status"] != "pass":
                        print("   ", json.dumps(r)[:1500])
                        break
    for pid, lid, code, want, needle in BROKEN:
        if lid not in [l.id for l in langs] or not LANGS[lid].available():
            continue
        p = load(pid)
        res = runner.run(p, lid, code, p["tests"][:3])
        text = (res.get("compile_output") or "") + res.get("stderr", "") + "".join(
            str(r.get("error", "")) for r in res.get("results", []))
        ok = res["status"] == want and (needle is None or needle in text)
        failures += not ok
        print("%s  broken %-8s expect %-14s got %s" % ("PASS" if ok else "FAIL", lid, want, res["status"]))
        if not ok:
            print(json.dumps(res)[:3000])
    print("\n%s" % ("ALL GOOD" if not failures else "%d FAILURE(S)" % failures))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
