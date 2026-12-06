"""Checks the time-travel debugger in Python and JavaScript.

    python3 tests/test_debugger.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "server"))
sys.path.insert(0, HERE)

import debugger  # noqa: E402
from reference_solutions import SOLUTIONS  # noqa: E402


def load(pid):
    with open(os.path.join(HERE, "..", "problems", pid + ".json")) as f:
        return json.load(f)


def main():
    fails = 0

    def check(name, cond, info=""):
        nonlocal fails
        print("%s  %s %s" % ("PASS" if cond else "FAIL", name, info))
        fails += not cond

    for lang in debugger.SUPPORTED:
        for pid in ("two-sum", "number-of-islands", "reverse-linked-list", "rotate-image", "invert-binary-tree"):
            p = load(pid)
            t = p["tests"][0]
            r = debugger.debug(p, lang, SOLUTIONS[pid][lang], t["args"], t["expected"], True)
            ok = r["steps"] and not r["error"] and not r["compile_error"] and not r["truncated"] and "got" in r
            check("%s %s" % (lang, pid), ok, "(%d steps)" % len(r["steps"]))
        p = load("number-of-islands")
        r = debugger.debug(p, lang, SOLUTIONS["number-of-islands"][lang], p["tests"][0]["args"])
        check("%s recursion stack" % lang, max(len(s["s"]) for s in r["steps"]) >= 3)

    p = load("two-sum")
    args = p["tests"][0]["args"]
    broken = {
        "python": {"loop": "class Solution:\n    def twoSum(self, nums, target):\n        while True:\n            pass\n",
                   "crash": "class Solution:\n    def twoSum(self, nums, target):\n        print('hi')\n        return nums[99]\n",
                   "syntax": "class Solution:\n    def twoSum(self, nums, target)\n        return []\n"},
        "javascript": {"loop": "var twoSum = function(nums, target) {\n  while (true) {}\n};\n",
                       "crash": "var twoSum = function(nums, target) {\n  console.log('hi');\n  return nums.a.b;\n};\n",
                       "syntax": "var twoSum = function(nums, target) {\n  return [0, 1\n};\n"},
    }
    for lang, cases in broken.items():
        r = debugger.debug(p, lang, cases["loop"], args)
        check("%s infinite loop is cut off" % lang, r["truncated"] and len(r["steps"]) == debugger.MAX_STEPS)
        r = debugger.debug(p, lang, cases["crash"], args)
        check("%s crash reported" % lang, bool(r["error"]) and r["stdout"] == "hi\n" and "/tmp" not in r["error"], repr(r["error"])[:80])
        r = debugger.debug(p, lang, cases["syntax"], args)
        check("%s syntax error reported" % lang, bool(r["compile_error"]) and not r["steps"])
    print("\nALL GOOD" if not fails else "\n%d FAILURE(S)" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
