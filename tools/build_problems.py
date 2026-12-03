"""Builds problems/*.json from the definitions below.

Expected outputs are computed by the Python reference solutions, so tests can never
disagree with the answer key. Run:  python3 tools/build_problems.py
To add a problem: append a dict to PROBLEMS with a `ref` function and `inputs`.
"""
import copy
import heapq
import json
import os
import random
from collections import defaultdict

OUT = os.path.join(os.path.dirname(__file__), "..", "problems")
R = random.Random(1337)


# ------------------------------------------------------------- references

def two_sum(nums, target):
    seen = {}
    for i, x in enumerate(nums):
        if target - x in seen:
            return [seen[target - x], i]
        seen[x] = i


def valid_parens(s):
    st, pairs = [], {")": "(", "]": "[", "}": "{"}
    for c in s:
        if c in pairs:
            if not st or st.pop() != pairs[c]:
                return False
        else:
            st.append(c)
    return not st


def group_anagrams(strs):
    g = defaultdict(list)
    for s in strs:
        g["".join(sorted(s))].append(s)
    return list(g.values())


def reverse_list(head):
    return head[::-1]


def invert_tree(root):
    # level-order list in, level-order list out
    if not root:
        return []
    nodes = [[root[0], None, None]]
    q, i, qi = [nodes[0]], 1, 0
    while i < len(root) and qi < len(q):
        n = q[qi]; qi += 1
        for side in (1, 2):
            if i < len(root) and root[i] is not None:
                c = [root[i], None, None]; n[side] = c; q.append(c)
            i += 1

    def inv(n):
        if n:
            n[1], n[2] = inv(n[2]), inv(n[1])
        return n
    inv(nodes[0])
    out, q, k = [], [nodes[0]], 0
    while k < len(q):
        c = q[k]; k += 1
        if c is None:
            out.append(None); continue
        out.append(c[0]); q.append(c[1]); q.append(c[2])
    while out and out[-1] is None:
        out.pop()
    return out


def num_islands(grid):
    g = [row[:] for row in grid]
    h, w, cnt = len(g), len(g[0]) if g else 0, 0
    for r in range(h):
        for c in range(w):
            if g[r][c] == "1":
                cnt += 1
                st = [(r, c)]; g[r][c] = "0"
                while st:
                    y, x = st.pop()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and g[ny][nx] == "1":
                            g[ny][nx] = "0"; st.append((ny, nx))
    return cnt


def rotate(matrix):
    return [list(r) for r in zip(*matrix[::-1])]


def climb(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def merge_intervals(iv):
    out = []
    for s, e in sorted(iv):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def longest_sub(s):
    last, best, lo = {}, 0, 0
    for i, c in enumerate(s):
        if last.get(c, -1) >= lo:
            lo = last[c] + 1
        last[c] = i
        best = max(best, i - lo + 1)
    return best


def coin_change(coins, amount):
    INF = amount + 1
    dp = [0] + [INF] * amount
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] + 1 < dp[a]:
                dp[a] = dp[a - c] + 1
    return dp[amount] if dp[amount] != INF else -1


def merge_k(lists):
    return list(heapq.merge(*lists))


def median(a, b):
    m = sorted(a + b)
    n = len(m)
    return float(m[n // 2]) if n % 2 else (m[n // 2 - 1] + m[n // 2]) / 2.0


def product_except_self(nums):
    n = len(nums)
    out = [1] * n
    p = 1
    for i in range(n):
        out[i] = p; p *= nums[i]
    p = 1
    for i in range(n - 1, -1, -1):
        out[i] *= p; p *= nums[i]
    return out


def max_depth(root):
    if not root:
        return 0
    # compute from level order
    depth = {0: 1}
    best = 1
    idx_nodes = [0]
    i, qi = 1, 0
    while i < len(root) and qi < len(idx_nodes):
        n = idx_nodes[qi]; qi += 1
        for _ in range(2):
            if i < len(root) and root[i] is not None:
                depth[i] = depth[n] + 1; best = max(best, depth[i]); idx_nodes.append(i)
            i += 1
    return best


# ------------------------------------------------------------- generators

def rand_tree(n, lo=-100, hi=100):
    if n == 0:
        return []
    vals = [R.randint(lo, hi) for _ in range(n)]
    out, slots, k = [vals[0]], 2, 1
    while k < n:
        if R.random() < 0.25 and slots > 1:
            out.append(None); slots -= 1
        else:
            out.append(vals[k]); k += 1; slots += 1
    while out and out[-1] is None:
        out.pop()
    return out


def two_sum_case(n):
    nums = R.sample(range(-10 ** 6, 10 ** 6), n)
    i, j = R.sample(range(n), 2)
    return [nums, nums[i] + nums[j]]


def parens_case(n):
    if R.random() < 0.5:
        st, out = [], []
        for _ in range(n):
            if st and R.random() < 0.5:
                out.append({"(": ")", "[": "]", "{": "}"}[st.pop()])
            else:
                c = R.choice("([{"); st.append(c); out.append(c)
        while st:
            out.append({"(": ")", "[": "]", "{": "}"}[st.pop()])
        return ["".join(out)]
    return ["".join(R.choice("()[]{}") for _ in range(n))]


def anagram_case(n):
    bases = ["".join(R.choice("abcdefg") for _ in range(R.randint(0, 5))) for _ in range(max(1, n // 3))]
    out = []
    for _ in range(n):
        b = list(R.choice(bases)); R.shuffle(b); out.append("".join(b))
    return [out]


def grid_case(h, w, p=0.45):
    return [[["1" if R.random() < p else "0" for _ in range(w)] for _ in range(h)]]


def matrix_case(n):
    return [[[R.randint(-1000, 1000) for _ in range(n)] for _ in range(n)]]


def intervals_case(n):
    out = []
    for _ in range(n):
        s = R.randint(0, 1000); out.append([s, s + R.randint(0, 60)])
    return [out]


def k_lists_case(k, maxlen):
    return [[sorted(R.randint(-1000, 1000) for _ in range(R.randint(0, maxlen))) for _ in range(k)]]


def median_case(n1, n2):
    return [sorted(R.randint(-10 ** 6, 10 ** 6) for _ in range(n1)), sorted(R.randint(-10 ** 6, 10 ** 6) for _ in range(n2))]


# --------------------------------------------------------------- problems

PROBLEMS = [
    dict(
        id="two-sum", title="Two Sum", difficulty="Easy", topic="Arrays & Hashing",
        description=(
            "You get an integer array `nums` and an integer `target`. Exactly one pair of different positions "
            "`i` and `j` has `nums[i] + nums[j] == target`.\n\n"
            "Return those two indices. You may return them in either order, and you may not use the same element twice."),
        constraints=["2 <= nums.length <= 10^4", "-10^9 <= nums[i], target <= 10^9", "Exactly one valid answer exists."],
        hints=["A brute-force double loop works, but can you do it in one pass?",
               "For each number, the partner you need is target - number. Where could you look that up in O(1)?"],
        function={"name": "twoSum", "params": [{"name": "nums", "type": "int[]"}, {"name": "target", "type": "int"}], "returns": "int[]"},
        compare="unordered", ref=two_sum,
        examples=[[[2, 7, 11, 15], 9], [[3, 2, 4], 6], [[3, 3], 6]],
        hidden=[[[-3, 4, 3, 90], 0], [[0, 4, 3, 0], 0], [[1, 5, 9, -2], 7]] + [two_sum_case(n) for n in (10, 100, 2000, 10000)],
    ),
    dict(
        id="valid-parentheses", title="Valid Parentheses", difficulty="Easy", topic="Stack",
        description=(
            "A string `s` contains only the characters `(`, `)`, `[`, `]`, `{` and `}`.\n\n"
            "Decide whether it is balanced: every opening bracket must be closed by the same kind of bracket, "
            "brackets must close in the reverse order they were opened, and no closing bracket may appear without a matching opener."),
        constraints=["1 <= s.length <= 10^4", "s consists of brackets only: ()[]{}"],
        hints=["The most recently opened bracket is the one that must close next. Which data structure gives you 'most recent' for free?"],
        function={"name": "isValid", "params": [{"name": "s", "type": "string"}], "returns": "bool"},
        ref=valid_parens,
        examples=[["()"], ["()[]{}"], ["(]"], ["([])"]],
        hidden=[["("], [")"], ["(("], ["){"], ["{[]}"], ["([)]"]] + [parens_case(n) for n in (10, 50, 500, 5000, 10000)],
    ),
    dict(
        id="group-anagrams", title="Group Anagrams", difficulty="Medium", topic="Arrays & Hashing",
        description=(
            "Given an array of strings `strs`, put words that are anagrams of each other into the same group.\n\n"
            "Two words are anagrams when one can be rearranged into the other using every letter exactly once. "
            "Return the groups in any order; the words inside each group may also be in any order."),
        constraints=["1 <= strs.length <= 10^4", "0 <= strs[i].length <= 100", "strs[i] contains lowercase English letters"],
        hints=["Anagrams look identical once their letters are sorted.", "Use that sorted form (or a 26-letter count) as a dictionary key."],
        function={"name": "groupAnagrams", "params": [{"name": "strs", "type": "string[]"}], "returns": "List<List<string>>"},
        compare="unordered_deep", ref=group_anagrams,
        examples=[[["eat", "tea", "tan", "ate", "nat", "bat"]], [[""]], [["a"]]],
        hidden=[[["", ""]], [["ab", "ba", "abc", "cab", "bca", "x"]]] + [anagram_case(n) for n in (10, 100, 1000)],
    ),
    dict(
        id="reverse-linked-list", title="Reverse Linked List", difficulty="Easy", topic="Linked List",
        description="You are handed the `head` of a singly linked list. Reverse the list in place and return the new head.",
        constraints=["0 <= number of nodes <= 5000", "-5000 <= Node.val <= 5000"],
        hints=["Walk the list once, keeping track of the previous node and re-pointing each `next` backwards.",
               "Can you also write it recursively?"],
        function={"name": "reverseList", "params": [{"name": "head", "type": "ListNode"}], "returns": "ListNode"},
        ref=reverse_list,
        examples=[[[1, 2, 3, 4, 5]], [[1, 2]], [[]]],
        hidden=[[[7]], [[-1, 0, 1]]] + [[[R.randint(-5000, 5000) for _ in range(n)]] for n in (10, 100, 5000)],
    ),
    dict(
        id="invert-binary-tree", title="Invert Binary Tree", difficulty="Easy", topic="Trees",
        description="Given the `root` of a binary tree, mirror it: swap the left and right child of every node. Return the root.",
        constraints=["0 <= number of nodes <= 100", "-100 <= Node.val <= 100"],
        hints=["If you already had both subtrees inverted, what is left to do at the root?"],
        function={"name": "invertTree", "params": [{"name": "root", "type": "TreeNode"}], "returns": "TreeNode"},
        ref=invert_tree,
        examples=[[[4, 2, 7, 1, 3, 6, 9]], [[2, 1, 3]], [[]]],
        hidden=[[[1]], [[1, 2]], [[1, None, 2]]] + [[rand_tree(n)] for n in (10, 30, 100)],
    ),
    dict(
        id="maximum-depth-of-binary-tree", title="Maximum Depth of Binary Tree", difficulty="Easy", topic="Trees",
        description=("Return the maximum depth of the binary tree rooted at `root`: the number of nodes on the longest "
                     "path from the root down to a leaf. An empty tree has depth 0."),
        constraints=["0 <= number of nodes <= 10^4", "-100 <= Node.val <= 100"],
        hints=["depth(node) = 1 + max(depth(left), depth(right))", "Or count levels with a breadth-first search."],
        function={"name": "maxDepth", "params": [{"name": "root", "type": "TreeNode"}], "returns": "int"},
        ref=max_depth,
        examples=[[[3, 9, 20, None, None, 15, 7]], [[1, None, 2]]],
        hidden=[[[]], [[0]]] + [[rand_tree(n)] for n in (10, 100, 1000)],
    ),
    dict(
        id="number-of-islands", title="Number of Islands", difficulty="Medium", topic="Graphs",
        description=(
            "You have a 2D map `grid` where `'1'` is land and `'0'` is water. Land cells that touch horizontally or "
            "vertically belong to the same island. Assume everything outside the grid is water.\n\nCount the islands."),
        constraints=["1 <= rows, cols <= 300", "grid[i][j] is '0' or '1'"],
        hints=["Scan every cell. When you hit unvisited land, you've found a new island.",
               "Flood-fill (DFS or BFS) from that cell to mark the whole island as visited."],
        function={"name": "numIslands", "params": [{"name": "grid", "type": "char[][]"}], "returns": "int"},
        ref=num_islands,
        examples=[
            [[["1", "1", "1", "1", "0"], ["1", "1", "0", "1", "0"], ["1", "1", "0", "0", "0"], ["0", "0", "0", "0", "0"]]],
            [[["1", "1", "0", "0", "0"], ["1", "1", "0", "0", "0"], ["0", "0", "1", "0", "0"], ["0", "0", "0", "1", "1"]]],
        ],
        hidden=[[[["0"]]], [[["1"]]], grid_case(1, 20), grid_case(20, 1), grid_case(10, 10), grid_case(60, 60), grid_case(150, 150, 0.6)],
    ),
    dict(
        id="rotate-image", title="Rotate Image", difficulty="Medium", topic="Matrix",
        description=(
            "Rotate the `n x n` matrix `matrix` by 90 degrees clockwise.\n\n"
            "Do it **in place**: modify the input matrix directly and don't allocate another 2D matrix. "
            "Nothing is returned; the grader checks `matrix` after your function finishes."),
        constraints=["1 <= n <= 20", "-1000 <= matrix[i][j] <= 1000"],
        hints=["A clockwise rotation equals a transpose followed by reversing each row."],
        function={"name": "rotate", "params": [{"name": "matrix", "type": "int[][]"}], "returns": "void", "outputArg": "matrix"},
        ref=rotate,
        examples=[[[[1, 2, 3], [4, 5, 6], [7, 8, 9]]], [[[5, 1, 9, 11], [2, 4, 8, 10], [13, 3, 6, 7], [15, 14, 12, 16]]]],
        hidden=[[[[1]]], [[[1, 2], [3, 4]]]] + [matrix_case(n) for n in (5, 10, 20)],
    ),
    dict(
        id="climbing-stairs", title="Climbing Stairs", difficulty="Easy", topic="Dynamic Programming",
        description=("A staircase has `n` steps. Each move climbs either 1 or 2 steps.\n\n"
                     "How many different sequences of moves get you exactly to the top?"),
        constraints=["1 <= n <= 45"],
        hints=["To land on step n your last move came from step n-1 or n-2.", "That recurrence should look familiar."],
        function={"name": "climbStairs", "params": [{"name": "n", "type": "int"}], "returns": "int"},
        ref=climb,
        examples=[[2], [3]],
        hidden=[[1], [4], [5], [10], [20], [35], [44], [45]],
    ),
    dict(
        id="merge-intervals", title="Merge Intervals", difficulty="Medium", topic="Intervals",
        description=("`intervals[i] = [start_i, end_i]`. Merge every group of overlapping intervals and return the "
                     "resulting non-overlapping intervals that cover exactly the same ranges. Intervals that only touch "
                     "(like [1,4] and [4,5]) count as overlapping. Any output order is accepted."),
        constraints=["1 <= intervals.length <= 10^4", "0 <= start_i <= end_i <= 10^4"],
        hints=["Sort by start time first.", "Then sweep once, extending the last merged interval or starting a new one."],
        function={"name": "merge", "params": [{"name": "intervals", "type": "int[][]"}], "returns": "int[][]"},
        compare="unordered", ref=merge_intervals,
        examples=[[[[1, 3], [2, 6], [8, 10], [15, 18]]], [[[1, 4], [4, 5]]], [[[4, 7], [1, 4]]]],
        hidden=[[[[1, 4], [0, 4]]], [[[1, 4], [2, 3]]], [[[5, 5]]]] + [intervals_case(n) for n in (10, 100, 5000)],
    ),
    dict(
        id="longest-substring-without-repeating-characters", title="Longest Substring Without Repeating Characters",
        difficulty="Medium", topic="Sliding Window",
        description="Find the length of the longest contiguous substring of `s` in which no character appears twice.",
        constraints=["0 <= s.length <= 5 * 10^4", "s may contain letters, digits, symbols and spaces"],
        hints=["Keep a window [lo, i] with no repeats.", "When s[i] repeats inside the window, jump lo past its previous position."],
        function={"name": "lengthOfLongestSubstring", "params": [{"name": "s", "type": "string"}], "returns": "int"},
        ref=longest_sub,
        examples=[["abcabcbb"], ["bbbbb"], ["pwwkew"]],
        hidden=[[""], [" "], ["au"], ["dvdf"], ["abba"], ["tmmzuxt"], ['a"b\\c d"e']] +
               [["".join(R.choice("abcdefghijklmnopqrstuvwxyz0123456789 ") for _ in range(n))] for n in (100, 10000, 50000)],
    ),
    dict(
        id="coin-change", title="Coin Change", difficulty="Medium", topic="Dynamic Programming",
        description=("You have unlimited coins of each denomination in `coins`. Return the fewest coins that add up to "
                     "exactly `amount`, or `-1` if that amount can't be made."),
        constraints=["1 <= coins.length <= 12", "1 <= coins[i] <= 2^31 - 1", "0 <= amount <= 10^4"],
        hints=["Greedy fails (try coins [1,3,4], amount 6).", "Let dp[a] be the fewest coins for amount a, and build it up from 0."],
        function={"name": "coinChange", "params": [{"name": "coins", "type": "int[]"}, {"name": "amount", "type": "int"}], "returns": "int"},
        ref=coin_change,
        examples=[[[1, 2, 5], 11], [[2], 3], [[1], 0]],
        hidden=[[[1, 3, 4], 6], [[2147483647], 2], [[186, 419, 83, 408], 6249], [[3, 7, 405, 436], 8839], [[1], 10000], [[5, 10], 3]],
    ),
    dict(
        id="product-of-array-except-self", title="Product of Array Except Self", difficulty="Medium", topic="Arrays & Hashing",
        description=("Return an array `answer` where `answer[i]` is the product of every element of `nums` except "
                     "`nums[i]`.\n\nDon't use division, and aim for O(n) time."),
        constraints=["2 <= nums.length <= 10^5", "-30 <= nums[i] <= 30", "Every prefix or suffix product fits in a 32-bit integer."],
        hints=["answer[i] = (product of everything left of i) * (product of everything right of i)."],
        function={"name": "productExceptSelf", "params": [{"name": "nums", "type": "int[]"}], "returns": "int[]"},
        ref=product_except_self,
        examples=[[[1, 2, 3, 4]], [[-1, 1, 0, -3, 3]]],
        hidden=[[[0, 0]], [[2, 3]], [[1, -1, 1, -1, 1]], [[R.choice([-2, -1, 1, 2]) for _ in range(20)]],
                [[R.choice([-1, 1]) for _ in range(5000)]], [[R.choice([-1, 1, 1, 1, 0]) for _ in range(5000)]]],
    ),
    dict(
        id="merge-k-sorted-lists", title="Merge k Sorted Lists", difficulty="Hard", topic="Heap / Priority Queue",
        description=("`lists` holds `k` linked lists, each already sorted in ascending order. Merge them into one "
                     "sorted linked list and return its head."),
        constraints=["0 <= k <= 10^4", "0 <= lists[i].length <= 500", "-10^4 <= Node.val <= 10^4", "Total nodes <= 10^4"],
        hints=["Merging lists two at a time works, but merging pairs in rounds (divide and conquer) is faster.",
               "Or keep the current head of every list in a min-heap."],
        function={"name": "mergeKLists", "params": [{"name": "lists", "type": "ListNode[]"}], "returns": "ListNode"},
        ref=merge_k,
        examples=[[[[1, 4, 5], [1, 3, 4], [2, 6]]], [[]], [[[]]]],
        hidden=[[[[], [1]]], [[[5], [1], [3]]]] + [k_lists_case(k, m) for k, m in ((5, 10), (50, 20), (200, 30))],
    ),
    dict(
        id="median-of-two-sorted-arrays", title="Median of Two Sorted Arrays", difficulty="Hard", topic="Binary Search",
        description=("`nums1` and `nums2` are sorted in ascending order. Return the median of all their elements combined.\n\n"
                     "The straightforward merge is O(m+n). The real challenge is O(log(m+n)). Answers within 1e-5 are accepted."),
        constraints=["0 <= m, n <= 1000", "1 <= m + n <= 2000", "-10^6 <= nums1[i], nums2[i] <= 10^6"],
        hints=["Binary-search a cut in the shorter array so the left halves of both arrays together hold half the elements.",
               "A valid cut has every left element <= every right element."],
        function={"name": "findMedianSortedArrays", "params": [{"name": "nums1", "type": "int[]"}, {"name": "nums2", "type": "int[]"}], "returns": "double"},
        ref=median,
        examples=[[[1, 3], [2]], [[1, 2], [3, 4]]],
        hidden=[[[], [1]], [[2], []], [[1, 1], [1, 1]], [[1, 2], [-1, 3]]] + [median_case(a, b) for a, b in ((5, 0), (0, 6), (10, 13), (1000, 999))],
    ),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".json"):
            os.remove(os.path.join(OUT, f))
    for order, p in enumerate(PROBLEMS):
        ref = p.pop("ref")
        examples, hidden = p.pop("examples"), p.pop("hidden")
        tests = [{"args": args, "expected": ref(*copy.deepcopy(args))} for args in examples + hidden]
        p["examples"] = len(examples)
        p["order"] = order
        p["tests"] = tests
        with open(os.path.join(OUT, p["id"] + ".json"), "w") as f:
            json.dump(p, f, indent=1)
    print("wrote %d problems" % len(PROBLEMS))


if __name__ == "__main__":
    main()
