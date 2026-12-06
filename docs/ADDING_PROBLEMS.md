# Adding problems

Problems live in `problems/*.json`, and the server reloads them automatically, so new buildings appear when you refresh the page. A new `topic` creates a new district.

The easiest way to add one is to append a definition to `tools/build_problems.py`. Expected outputs are computed from a Python reference solution, so the answer key can't contain typos. Then run:

```bash
python3 tools/build_problems.py
```

Or write the JSON by hand:

```json
{
  "id": "two-sum",
  "title": "Two Sum",
  "difficulty": "Easy",
  "topic": "Arrays & Hashing",
  "order": 0,
  "description": "Markdown-ish text. Use `code` and **bold**; blank lines split paragraphs.",
  "constraints": ["2 <= nums.length <= 10^4"],
  "hints": ["first tip", "second tip"],
  "function": {
    "name": "twoSum",
    "params": [{"name": "nums", "type": "int[]"}, {"name": "target", "type": "int"}],
    "returns": "int[]"
  },
  "compare": "unordered",
  "examples": 2,
  "tests": [
    {"args": [[2, 7, 11, 15], 9], "expected": [0, 1]},
    {"args": [[3, 2, 4], 6], "expected": [1, 2]},
    {"args": [[3, 3], 6], "expected": [0, 1]}
  ]
}
```

- **Types:** `int`, `long`, `double`, `bool`, `string`, `char`, arrays like `int[]` / `char[][]`, `List<T>`, `ListNode` (written as a JSON list), `TreeNode` (level-order list with `null`s, LeetCode style) and `Node` (graph node, written as a 1-indexed adjacency list; the grader also checks it's a deep copy).
- **Special parameters:** `{"name": "pos", "type": "int", "role": "cycle", "target": "head"}` links the list's tail to node `pos` and isn't passed to the function. `{"name": "p", "type": "TreeNode", "role": "nodeIn", "target": "root"}` is written as a value in the tests, and the function receives that node of `root`.
- **Design problems** (`Trie`, ...): replace `name`/`params`/`returns` with `"class"`, `"ctor"` and `"methods"`. Each test is `[operations, arguments]` with the list of return values as expected output, like LeetCode. Add `"roundtrip": ["encode", "decode"]` to feed one value through both methods on separate instances.
- **Several right answers:** set `"checker"` to a function in `CHECKERS` in `server/runner.py`.
- **`leetcode`** (the problem's leetcode.com slug) is what LeetCode sync submits to; `"premium": true` skips it for accounts without Premium; `"hideUnlessSolved": true` keeps a problem out of the city unless the player already cracked it.
- **In-place problems:** use `"returns": "void"` with `"outputArg": "<param name>"`. The grader checks that argument after your function returns.
- **`compare`:** `exact` (default), `unordered` (top-level order doesn't matter), `unordered_inner`, or `unordered_deep` (no order anywhere). Doubles are compared within `1e-5`, or within `"tolerance"` if you set it.
- **`examples`:** how many of the first tests are shown in the briefing and used by Test run. The rest are hidden locks.
