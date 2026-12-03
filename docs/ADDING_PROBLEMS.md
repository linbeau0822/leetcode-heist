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

- **Types:** `int`, `long`, `double`, `bool`, `string`, `char`, arrays like `int[]` / `char[][]`, `List<T>`, `ListNode` (written as a JSON list) and `TreeNode` (level-order list with `null`s, LeetCode style).
- **In-place problems:** use `"returns": "void"` with `"outputArg": "<param name>"`. The grader checks that argument after your function returns.
- **`compare`:** `exact` (default), `unordered` (top-level order doesn't matter), `unordered_inner`, or `unordered_deep` (no order anywhere). Doubles are compared within `1e-5`, or within `"tolerance"` if you set it.
- **`examples`:** how many of the first tests are shown in the briefing and used by Test run. The rest are hidden locks.
