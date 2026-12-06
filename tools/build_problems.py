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
import sys
from collections import defaultdict

OUT = os.path.join(os.path.dirname(__file__), "..", "problems")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
from typesys import FnSpec  # noqa: E402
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



# ================================================================ NeetCode 75 additions

class TN:
    __slots__ = ("val", "left", "right")

    def __init__(self, v, l=None, r=None):
        self.val, self.left, self.right = v, l, r


def T(a):
    """level-order list -> TN"""
    if not a:
        return None
    root = TN(a[0]); q, i, qi = [root], 1, 0
    while i < len(a) and qi < len(q):
        n = q[qi]; qi += 1
        if i < len(a) and a[i] is not None:
            n.left = TN(a[i]); q.append(n.left)
        i += 1
        if i < len(a) and a[i] is not None:
            n.right = TN(a[i]); q.append(n.right)
        i += 1
    return root


def S(n):
    """TN -> level-order list"""
    if n is None:
        return []
    out, q, k = [], [n], 0
    while k < len(q):
        c = q[k]; k += 1
        if c is None:
            out.append(None); continue
        out.append(c.val); q.append(c.left); q.append(c.right)
    while out and out[-1] is None:
        out.pop()
    return out


def inorder(n, out):
    st = []
    while st or n:
        while n:
            st.append(n); n = n.left
        n = st.pop(); out.append(n.val); n = n.right
    return out


def bst_from(vals):
    root = None
    for v in vals:
        if root is None:
            root = TN(v); continue
        c = root
        while True:
            if v < c.val:
                if c.left is None:
                    c.left = TN(v); break
                c = c.left
            else:
                if c.right is None:
                    c.right = TN(v); break
                c = c.right
    return root


def rand_bst(n, lo=-10 ** 4, hi=10 ** 4):
    vals = R.sample(range(lo, hi + 1), n)
    return S(bst_from(vals))


def rand_tree_shape(vals):
    """random binary tree holding exactly these values"""
    if not vals:
        return []
    nodes = [TN(v) for v in vals]
    open_ = [(nodes[0], 0), (nodes[0], 1)]
    for n in nodes[1:]:
        k = R.randrange(len(open_))
        p, side = open_.pop(k)
        if side == 0:
            p.left = n
        else:
            p.right = n
        open_ += [(n, 0), (n, 1)]
    return S(nodes[0])


# ---- references
def contains_duplicate(nums):
    return len(set(nums)) != len(nums)


def is_anagram(s, t):
    return sorted(s) == sorted(t)


def top_k(nums, k):
    from collections import Counter
    return [x for x, _ in Counter(nums).most_common(k)]


def codec_roundtrip(strs):
    return list(strs)


def longest_consecutive(nums):
    st, best = set(nums), 0
    for x in st:
        if x - 1 not in st:
            y = x
            while y + 1 in st:
                y += 1
            best = max(best, y - x + 1)
    return best


def is_palindrome(s):
    t = [c.lower() for c in s if c.isalnum()]
    return t == t[::-1]


def three_sum(nums):
    a, out = sorted(nums), set()
    for i in range(len(a)):
        if i and a[i] == a[i - 1]:
            continue
        lo, hi = i + 1, len(a) - 1
        while lo < hi:
            s = a[i] + a[lo] + a[hi]
            if s < 0:
                lo += 1
            elif s > 0:
                hi -= 1
            else:
                out.add((a[i], a[lo], a[hi])); lo += 1; hi -= 1
    return [list(t) for t in sorted(out)]


def max_area(h):
    lo, hi, best = 0, len(h) - 1, 0
    while lo < hi:
        best = max(best, (hi - lo) * min(h[lo], h[hi]))
        if h[lo] < h[hi]:
            lo += 1
        else:
            hi -= 1
    return best


def max_profit(p):
    lo, best = float("inf"), 0
    for x in p:
        lo = min(lo, x); best = max(best, x - lo)
    return best


def char_replacement(s, k):
    cnt, lo, top, best = {}, 0, 0, 0
    for i, c in enumerate(s):
        cnt[c] = cnt.get(c, 0) + 1; top = max(top, cnt[c])
        while i - lo + 1 - top > k:
            cnt[s[lo]] -= 1; lo += 1
        best = max(best, i - lo + 1)
    return best


def find_min(nums):
    return min(nums)


def search_rotated(nums, target):
    return nums.index(target) if target in nums else -1


def merge_two(a, b):
    return sorted(a + b)


def has_cycle(vals, pos):
    return pos != -1


def reorder(vals):
    out, lo, hi = [], 0, len(vals) - 1
    while lo <= hi:
        out.append(vals[lo])
        if lo != hi:
            out.append(vals[hi])
        lo += 1; hi -= 1
    return out


def remove_nth(vals, n):
    return vals[:len(vals) - n] + vals[len(vals) - n + 1:]


def same_tree(p, q):
    return p == q


def is_subtree(root, sub):
    target = S(T(sub))

    def walk(n):
        if n is None:
            return False
        return S(n) == target or walk(n.left) or walk(n.right)
    return walk(T(root))


def lca_bst(root, p, q):
    n = T(root)
    while n:
        if p < n.val and q < n.val:
            n = n.left
        elif p > n.val and q > n.val:
            n = n.right
        else:
            return S(n)


def level_order(root):
    out, lvl = [], [T(root)] if root else []
    while lvl:
        out.append([n.val for n in lvl])
        lvl = [c for n in lvl for c in (n.left, n.right) if c]
    return out


def is_valid_bst(root):
    def ok(n, lo, hi):
        if n is None:
            return True
        return lo < n.val < hi and ok(n.left, lo, n.val) and ok(n.right, n.val, hi)
    return ok(T(root), float("-inf"), float("inf"))


def kth_smallest(root, k):
    return inorder(T(root), [])[k - 1]


def build_tree(pre, ino):
    pos = {v: i for i, v in enumerate(ino)}
    it = iter(pre)

    def go(lo, hi):
        if lo > hi:
            return None
        v = next(it); n = TN(v)
        n.left = go(lo, pos[v] - 1); n.right = go(pos[v] + 1, hi)
        return n
    import sys
    sys.setrecursionlimit(10000)
    return S(go(0, len(ino) - 1))


def trie_ops(ops, args):
    words, out = set(), [None]
    for op, a in zip(ops[1:], args[1:]):
        if op == "insert":
            words.add(a[0]); out.append(None)
        elif op == "search":
            out.append(a[0] in words)
        else:
            out.append(any(w.startswith(a[0]) for w in words))
    return out


def word_dict_ops(ops, args):
    import re as _re
    words, out = set(), [None]
    for op, a in zip(ops[1:], args[1:]):
        if op == "addWord":
            words.add(a[0]); out.append(None)
        else:
            rx = _re.compile(_re.escape(a[0]).replace("\\.", "."))
            out.append(any(rx.fullmatch(w) for w in words))
    return out


def combination_sum(cands, target):
    out = []
    cs = sorted(cands)

    def go(i, left, cur):
        if left == 0:
            out.append(cur[:]); return
        for j in range(i, len(cs)):
            if cs[j] > left:
                break
            cur.append(cs[j]); go(j, left - cs[j], cur); cur.pop()
    go(0, target, [])
    return out


def word_exist(board, word):
    h, w = len(board), len(board[0])
    b = [row[:] for row in board]

    def dfs(r, c, i):
        if i == len(word):
            return True
        if not (0 <= r < h and 0 <= c < w) or b[r][c] != word[i]:
            return False
        b[r][c] = "#"
        found = any(dfs(r + dr, c + dc, i + 1) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        b[r][c] = word[i]
        return found
    return any(dfs(r, c, 0) for r in range(h) for c in range(w))


def clone_graph(adj):
    return [list(x) for x in adj]


def pacific_atlantic(hts):
    h, w = len(hts), len(hts[0])

    def flow(starts):
        seen, st = set(starts), list(starts)
        while st:
            r, c = st.pop()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                y, x = r + dr, c + dc
                if 0 <= y < h and 0 <= x < w and (y, x) not in seen and hts[y][x] >= hts[r][c]:
                    seen.add((y, x)); st.append((y, x))
        return seen
    pac = flow([(0, c) for c in range(w)] + [(r, 0) for r in range(h)])
    atl = flow([(h - 1, c) for c in range(w)] + [(r, w - 1) for r in range(h)])
    return [list(x) for x in sorted(pac & atl)]


def can_finish(n, pre):
    indeg, g = [0] * n, [[] for _ in range(n)]
    for a, b in pre:
        g[b].append(a); indeg[a] += 1
    q = [i for i in range(n) if indeg[i] == 0]
    for x in q:
        for y in g[x]:
            indeg[y] -= 1
            if indeg[y] == 0:
                q.append(y)
    return len(q) == n


def _uf_components(n, edges):
    par = list(range(n))

    def f(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    comps, cyc = n, False
    for a, b in edges:
        ra, rb = f(a), f(b)
        if ra == rb:
            cyc = True
        else:
            par[ra] = rb; comps -= 1
    return comps, cyc


def count_components(n, edges):
    return _uf_components(n, edges)[0]


def valid_tree(n, edges):
    comps, cyc = _uf_components(n, edges)
    return comps == 1 and not cyc


def rob(nums):
    a = b = 0
    for x in nums:
        a, b = b, max(b, a + x)
    return b


def rob2(nums):
    if len(nums) == 1:
        return nums[0]
    return max(rob(nums[1:]), rob(nums[:-1]))


def longest_pal(s):
    best = ""
    for c in range(len(s)):
        for lo, hi in ((c, c), (c, c + 1)):
            while lo >= 0 and hi < len(s) and s[lo] == s[hi]:
                lo -= 1; hi += 1
            if hi - lo - 1 > len(best):
                best = s[lo + 1:hi]
    return best


def count_pal(s):
    n = 0
    for c in range(len(s)):
        for lo, hi in ((c, c), (c, c + 1)):
            while lo >= 0 and hi < len(s) and s[lo] == s[hi]:
                n += 1; lo -= 1; hi += 1
    return n


def num_decodings(s):
    a, b = 1, 1 if s[0] != "0" else 0
    for i in range(1, len(s)):
        c = (b if s[i] != "0" else 0) + (a if 10 <= int(s[i - 1:i + 1]) <= 26 else 0)
        a, b = b, c
    return b


def max_product(nums):
    hi = lo = best = nums[0]
    for x in nums[1:]:
        hi, lo = max(x, hi * x, lo * x), min(x, hi * x, lo * x)
        best = max(best, hi)
    return best


def word_break(s, words):
    ws = set(words)
    ok = [True] + [False] * len(s)
    for i in range(1, len(s) + 1):
        ok[i] = any(ok[j] and s[j:i] in ws for j in range(max(0, i - 20), i))
    return ok[-1]


def lis(nums):
    import bisect
    tails = []
    for x in nums:
        i = bisect.bisect_left(tails, x)
        if i == len(tails):
            tails.append(x)
        else:
            tails[i] = x
    return len(tails)


def unique_paths(m, n):
    from math import comb
    return comb(m + n - 2, m - 1)


def lcs(a, b):
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def max_subarray(nums):
    best = cur = nums[0]
    for x in nums[1:]:
        cur = max(x, cur + x); best = max(best, cur)
    return best


def can_jump(nums):
    reach = 0
    for i, x in enumerate(nums):
        if i > reach:
            return False
        reach = max(reach, i + x)
    return True


def insert_interval(iv, new):
    return merge_intervals(iv + [new])


def erase_overlap(iv):
    end, keep = float("-inf"), 0
    for s, e in sorted(iv, key=lambda x: x[1]):
        if s >= end:
            keep += 1; end = e
    return len(iv) - keep


def can_attend(iv):
    iv = sorted(iv)
    return all(iv[i][0] >= iv[i - 1][1] for i in range(1, len(iv)))


def min_rooms(iv):
    ev = sorted([(s, 1) for s, _ in iv] + [(e, -1) for _, e in iv])
    cur = best = 0
    for _, d in ev:
        cur += d; best = max(best, cur)
    return best


def spiral(m):
    out, m = [], [row[:] for row in m]
    while m:
        out += m.pop(0)
        m = [list(r) for r in zip(*m)][::-1]
    return out


def set_zeroes(m):
    rows = {r for r, row in enumerate(m) for x in row if x == 0}
    cols = {c for row in m for c, x in enumerate(row) if x == 0}
    return [[0 if r in rows or c in cols else x for c, x in enumerate(row)] for r, row in enumerate(m)]


def hamming(n):
    return bin(n).count("1")


def count_bits(n):
    return [bin(i).count("1") for i in range(n + 1)]


def reverse_bits(n):
    return int(format(n, "032b")[::-1], 2)


def missing_number(nums):
    return len(nums) * (len(nums) + 1) // 2 - sum(nums)


def get_sum(a, b):
    return a + b


# ---- generators
def ints(n, lo, hi):
    return [R.randint(lo, hi) for _ in range(n)]


def rotated(n):
    a = sorted(R.sample(range(-5000, 5001), n))
    k = R.randrange(n)
    return a[k:] + a[:k]


def top_k_case(distinct, k):
    vals = R.sample(range(-10 ** 4, 10 ** 4), distinct)
    freqs = R.sample(range(1, distinct + 20), distinct)   # all different, so the top k is unique
    nums = [v for v, f in zip(vals, freqs) for _ in range(f)]
    R.shuffle(nums)
    return [nums, k]


def ascii_word(n):
    return "".join(chr(R.randint(32, 126)) for _ in range(n))


def trie_case(n_ops, alphabet="abc", maxlen=6):
    ops, args, words = ["Trie"], [[]], []
    for _ in range(n_ops):
        r = R.random()
        w = "".join(R.choice(alphabet) for _ in range(R.randint(1, maxlen)))
        if r < 0.4 or not words:
            ops.append("insert"); args.append([w]); words.append(w)
        elif r < 0.7:
            ops.append("search"); args.append([R.choice(words) if R.random() < 0.5 else w])
        else:
            src = R.choice(words) if R.random() < 0.6 else w
            ops.append("startsWith"); args.append([src[:R.randint(1, len(src))]])
    return [ops, args]


def word_dict_case(n_ops, alphabet="abcd", maxlen=5):
    ops, args, words = ["WordDictionary"], [[]], []
    for _ in range(n_ops):
        w = "".join(R.choice(alphabet) for _ in range(R.randint(1, maxlen)))
        if R.random() < 0.45 or not words:
            ops.append("addWord"); args.append([w]); words.append(w)
        else:
            q = list(R.choice(words) if R.random() < 0.6 else w)
            for _ in range(R.randint(0, min(2, len(q)))):
                q[R.randrange(len(q))] = "."
            ops.append("search"); args.append(["".join(q)])
    return [ops, args]


def board_case(h, w, wordlen, alphabet="ABCE"):
    b = [[R.choice(alphabet) for _ in range(w)] for _ in range(h)]
    if R.random() < 0.6:   # trace a real path so the word exists
        r, c, word, seen = R.randrange(h), R.randrange(w), "", set()
        for _ in range(wordlen):
            seen.add((r, c)); word += b[r][c]
            nxt = [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                   if 0 <= r + dr < h and 0 <= c + dc < w and (r + dr, c + dc) not in seen]
            if not nxt:
                break
            r, c = R.choice(nxt)
    else:
        word = "".join(R.choice(alphabet) for _ in range(wordlen))
    return [b, word]


def graph_case(n, p):
    adj = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if R.random() < p or j == i + 1:   # keep it connected
                adj[i].append(j + 1); adj[j].append(i + 1)
    for a in adj:
        R.shuffle(a)
    return [adj]


def edges_case(n, m, tree=False):
    if tree:
        edges = [[R.randrange(i), i] for i in range(1, n)]
    else:
        pairs = set()
        while len(pairs) < m:
            a, b = R.sample(range(n), 2)
            pairs.add((min(a, b), max(a, b)))
        edges = [list(p) for p in pairs]
    R.shuffle(edges)
    return [n, edges]


def courses_case(n, m, acyclic):
    order = list(range(n)); R.shuffle(order)
    rank = {c: i for i, c in enumerate(order)}
    pairs = set()
    while len(pairs) < m:
        a, b = R.sample(range(n), 2)
        if acyclic and rank[a] < rank[b]:
            a, b = b, a
        pairs.add((a, b))
    return [n, [list(p) for p in pairs]]


def meetings_case(n, span=10 ** 4):
    out = []
    for _ in range(n):
        s = R.randint(0, span); out.append([s, s + R.randint(1, 200)])
    return [out]


def sorted_disjoint(n):
    pts = sorted(R.sample(range(0, 10 ** 5), 2 * n))
    return [[pts[2 * i], pts[2 * i + 1]] for i in range(n)]


def decode_case(n):
    s = R.choice("123456789")
    while len(s) < n:
        s += R.choice("1212121203456789" if s[-1] in "12" else "123456789")
    return [s]


def wb_case(n_words, s_len, solvable):
    words = list({"".join(R.choice("ab") for _ in range(R.randint(1, 6))) for _ in range(n_words)})
    if solvable:
        s = ""
        while len(s) < s_len:
            s += R.choice(words)
    else:
        s = "".join(R.choice("ab") for _ in range(s_len - 1)) + "c"
    return [s, words]


def prod_case(n):
    out = []
    while len(out) < n:
        out += [R.choice([-2, -1, 1, 2, 3]) for _ in range(R.randint(1, 15))] + [0]
    return out[:n]


def ll(n, lo=-100, hi=100):
    return sorted(ints(n, lo, hi))


def pre(n, out):
    if n:
        out.append(n.val); pre(n.left, out); pre(n.right, out)
    return out


A = "Arrays & Hashing"
NEW = [
    # ---------------------------------------------------------------- Arrays & Hashing
    dict(
        id="contains-duplicate", title="Contains Duplicate", difficulty="Easy", topic=A,
        description="Return `true` if some value shows up at least twice in `nums`, and `false` if every element is distinct.",
        constraints=["1 <= nums.length <= 10^5", "-10^9 <= nums[i] <= 10^9"],
        hints=["Sorting puts equal values next to each other.", "A hash set answers 'have I seen this before?' in O(1)."],
        function={"name": "containsDuplicate", "params": [{"name": "nums", "type": "int[]"}], "returns": "bool"},
        ref=contains_duplicate,
        examples=[[[1, 2, 3, 1]], [[1, 2, 3, 4]], [[1, 1, 1, 3, 3, 4, 3, 2, 4, 2]]],
        hidden=[[[7]], [[-1, 1]], [[0, 0]], [R.sample(range(-10 ** 9, 10 ** 9), 10 ** 4)],
                [R.sample(range(10 ** 6), 9999) + [123]], [ints(5000, -50, 50)]],
    ),
    dict(
        id="valid-anagram", title="Valid Anagram", difficulty="Easy", topic=A,
        description="Decide whether `t` uses exactly the same letters as `s`, each the same number of times (in any order).",
        constraints=["1 <= s.length, t.length <= 5 * 10^4", "s and t contain lowercase English letters"],
        hints=["Different lengths can never match.", "Count the letters of one word up and the other down; every count must end at zero."],
        function={"name": "isAnagram", "params": [{"name": "s", "type": "string"}, {"name": "t", "type": "string"}], "returns": "bool"},
        ref=is_anagram,
        examples=[["anagram", "nagaram"], ["rat", "car"]],
        hidden=[["a", "a"], ["a", "b"], ["ab", "a"], ["aacc", "ccac"]] +
               [(lambda w: [w, "".join(R.sample(w, len(w)))])("".join(R.choice("abcxyz") for _ in range(n))) for n in (50, 50000)] +
               [["".join(R.choice("ab") for _ in range(1000)), "".join(R.choice("ab") for _ in range(1000))]],
    ),
    dict(
        id="top-k-frequent-elements", title="Top K Frequent Elements", difficulty="Medium", topic=A,
        description=("Return the `k` values that appear most often in `nums`, in any order. "
                     "The test data guarantees the answer is unique.\n\nBeat O(n log n) if you can."),
        constraints=["1 <= nums.length <= 10^5", "-10^4 <= nums[i] <= 10^4", "1 <= k <= number of distinct values",
                     "The answer is unique."],
        hints=["Count everything with a hash map first.", "A value's frequency is between 1 and n, so you can bucket values by count instead of sorting."],
        function={"name": "topKFrequent", "params": [{"name": "nums", "type": "int[]"}, {"name": "k", "type": "int"}], "returns": "int[]"},
        compare="unordered", ref=top_k,
        examples=[[[1, 1, 1, 2, 2, 3], 2], [[1], 1], [[1, 2, 1, 2, 1, 2, 3, 1, 3, 2], 2]],
        hidden=[[[4, 4, -1], 1], [[5, 6], 2]] + [top_k_case(d, k) for d, k in ((10, 3), (50, 10), (150, 1), (150, 20))],
    ),
    dict(
        id="encode-and-decode-strings", title="Encode and Decode Strings", difficulty="Medium", topic=A,
        description=("Design `encode`, which packs a list of strings into one string, and `decode`, which unpacks it back into the "
                     "original list.\n\nThe strings may contain **any** ASCII character, including whatever separator you might "
                     "be tempted to use. The grader calls `encode` on one `Codec` and `decode` on a **fresh** `Codec`, so you can't "
                     "smuggle the list through an object field."),
        constraints=["1 <= strs.length <= 200", "0 <= strs[i].length <= 200", "strs[i] contains any of the 256 ASCII characters"],
        hints=["A delimiter alone fails as soon as a string contains it.", "Prefix each string with its length and a marker, like `5#hello`."],
        function={"class": "Codec", "methods": [
            {"name": "encode", "params": [{"name": "strs", "type": "List<string>"}], "returns": "string", "mut": False},
            {"name": "decode", "params": [{"name": "s", "type": "string"}], "returns": "List<string>", "mut": False}],
            "roundtrip": ["encode", "decode"]},
        ref=codec_roundtrip,
        examples=[[["neet", "code", "love", "you"]], [["we", "say", ":", "yes"]], [[""]]],
        hidden=[[["", ""]], [["#", "##", "3#abc"]], [["a,b", "c;d", "", "e|f"]], [["line\nbreak", "tab\there", "quote\"s"]],
                [[ascii_word(R.randint(0, 200)) for _ in range(200)]], [["7"] * 50]],
    ),
    dict(
        id="longest-consecutive-sequence", title="Longest Consecutive Sequence", difficulty="Medium", topic=A,
        description=("Return the length of the longest run of consecutive integers (like 4, 5, 6, 7) whose values all appear in "
                     "`nums`. The values can be in any order in the array.\n\nAim for O(n) time."),
        constraints=["0 <= nums.length <= 10^5", "-10^9 <= nums[i] <= 10^9"],
        hints=["Put everything in a set.", "Only start counting from a value x when x - 1 is missing: that's the beginning of a run."],
        function={"name": "longestConsecutive", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=longest_consecutive,
        examples=[[[100, 4, 200, 1, 3, 2]], [[0, 3, 7, 2, 5, 8, 4, 6, 0, 1]], [[1, 0, 1, 2]]],
        hidden=[[[]], [[5]], [[-1, -2, 1, 0]], [[10 ** 9, -10 ** 9]], [R.sample(range(10 ** 5), 10 ** 4)],
                [R.sample(range(-3000, 3000), 6000)]],
    ),
    # ---------------------------------------------------------------- Two Pointers
    dict(
        id="valid-palindrome", title="Valid Palindrome", difficulty="Easy", topic="Two Pointers",
        description=("Ignore every character that isn't a letter or digit, and ignore case. "
                     "Does what's left of `s` read the same forwards and backwards?"),
        constraints=["1 <= s.length <= 2 * 10^5", "s contains printable ASCII characters"],
        hints=["Walk one pointer in from each end, skipping anything that isn't alphanumeric."],
        function={"name": "isPalindrome", "params": [{"name": "s", "type": "string"}], "returns": "bool"},
        ref=is_palindrome,
        examples=[["A man, a plan, a canal: Panama"], ["race a car"], [" "]],
        hidden=[["0P"], ["a."], [".,"], ["ab_a"], ["No 'x' in Nixon"], ["Was it a car or a cat I saw?"]] +
               [(lambda h: [h + "!" + h[::-1].upper()])("".join(R.choice("abc12 ,") for _ in range(5000)))],
    ),
    dict(
        id="3sum", title="3Sum", difficulty="Medium", topic="Two Pointers",
        description=("Find every **distinct** triplet of values `[a, b, c]` taken from three different positions of `nums` with "
                     "`a + b + c == 0`. Each triplet should appear once; triplets and the numbers inside them may be in any order."),
        constraints=["3 <= nums.length <= 3000", "-10^5 <= nums[i] <= 10^5"],
        hints=["Sort first.", "Fix the first number, then find pairs summing to its negative with two pointers. Skip repeated values to avoid duplicates."],
        function={"name": "threeSum", "params": [{"name": "nums", "type": "int[]"}], "returns": "List<List<int>>"},
        compare="unordered_deep", ref=three_sum,
        examples=[[[-1, 0, 1, 2, -1, -4]], [[0, 1, 1]], [[0, 0, 0]]],
        hidden=[[[0, 0, 0, 0]], [[-2, 0, 1, 1, 2]], [[1, 2, -2, -1]], [[3, -2, 1, 0]], [ints(300, -50, 50)], [ints(3000, -10 ** 5, 10 ** 5)],
                [ints(3000, -20, 20)]],
    ),
    dict(
        id="container-with-most-water", title="Container With Most Water", difficulty="Medium", topic="Two Pointers",
        description=("`height[i]` is a vertical wall at position `i`. Pick two walls; together with the floor they hold water up to "
                     "the shorter wall. Return the largest amount of water (width times that height) any pair can hold."),
        constraints=["2 <= height.length <= 10^5", "0 <= height[i] <= 10^4"],
        hints=["Start with the widest pair.", "Moving the taller wall inward can never help. Move the shorter one."],
        function={"name": "maxArea", "params": [{"name": "height", "type": "int[]"}], "returns": "int"},
        ref=max_area,
        examples=[[[1, 8, 6, 2, 5, 4, 8, 3, 7]], [[1, 1]]],
        hidden=[[[4, 3, 2, 1, 4]], [[1, 2, 1]], [[0, 0]], [ints(1000, 0, 10 ** 4)], [ints(10 ** 4, 0, 10 ** 4)], [list(range(10 ** 4))]],
    ),
    # ---------------------------------------------------------------- Sliding Window
    dict(
        id="best-time-to-buy-and-sell-stock", title="Best Time to Buy and Sell Stock", difficulty="Easy", topic="Sliding Window",
        description=("`prices[i]` is a stock's price on day `i`. Buy on one day and sell on a **later** day. "
                     "Return the best profit you can make, or `0` if no trade makes money."),
        constraints=["1 <= prices.length <= 10^5", "0 <= prices[i] <= 10^4"],
        hints=["Track the cheapest price seen so far as you scan left to right."],
        function={"name": "maxProfit", "params": [{"name": "prices", "type": "int[]"}], "returns": "int"},
        ref=max_profit,
        examples=[[[7, 1, 5, 3, 6, 4]], [[7, 6, 4, 3, 1]]],
        hidden=[[[1]], [[2, 4, 1]], [[3, 3, 3]], [[1, 2]], [ints(10 ** 4, 0, 10 ** 4)], [list(range(10 ** 4, 0, -1))]],
    ),
    dict(
        id="longest-repeating-character-replacement", title="Longest Repeating Character Replacement", difficulty="Medium",
        topic="Sliding Window",
        description=("`s` is made of uppercase letters. You may change at most `k` characters to any other uppercase letter. "
                     "Return the length of the longest substring you can turn into one repeated letter."),
        constraints=["1 <= s.length <= 10^5", "0 <= k <= s.length"],
        hints=["A window is fixable when (window length - count of its most common letter) <= k.",
               "Grow the window to the right; shrink from the left only when it stops being fixable."],
        function={"name": "characterReplacement", "params": [{"name": "s", "type": "string"}, {"name": "k", "type": "int"}], "returns": "int"},
        ref=char_replacement,
        examples=[["ABAB", 2], ["AABABBA", 1]],
        hidden=[["A", 0], ["ABCDE", 0], ["ABCDE", 5], ["AAAA", 2], ["".join(R.choice("AB") for _ in range(1000)), 10],
                ["".join(R.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(10 ** 5)), 50]],
    ),
    # ---------------------------------------------------------------- Binary Search
    dict(
        id="find-minimum-in-rotated-sorted-array", title="Find Minimum in Rotated Sorted Array", difficulty="Medium",
        topic="Binary Search",
        description=("A sorted array of **distinct** integers was rotated: some prefix was moved to the end "
                     "(for example `[0,1,2,4,5,6,7]` might become `[4,5,6,7,0,1,2]`). Return the smallest element in O(log n) time."),
        constraints=["1 <= nums.length <= 5000", "-5000 <= nums[i] <= 5000", "All values are distinct."],
        hints=["Compare the middle element with the last one: that tells you which half holds the drop."],
        function={"name": "findMin", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=find_min,
        examples=[[[3, 4, 5, 1, 2]], [[4, 5, 6, 7, 0, 1, 2]], [[11, 13, 15, 17]]],
        hidden=[[[1]], [[2, 1]], [[1, 2]], [[5, 1, 2, 3, 4]]] + [[rotated(n)] for n in (10, 100, 5000, 5000)],
    ),
    dict(
        id="search-in-rotated-sorted-array", title="Search in Rotated Sorted Array", difficulty="Medium", topic="Binary Search",
        description=("`nums` is a sorted array of distinct integers that may have been rotated at an unknown point. "
                     "Return the index of `target`, or `-1` if it's not there. Your solution must run in O(log n)."),
        constraints=["1 <= nums.length <= 5000", "-10^4 <= nums[i], target <= 10^4", "All values are distinct."],
        hints=["At any midpoint, at least one half is sorted normally.", "Check whether target lies inside the sorted half; if not, search the other half."],
        function={"name": "search", "params": [{"name": "nums", "type": "int[]"}, {"name": "target", "type": "int"}], "returns": "int"},
        ref=search_rotated,
        examples=[[[4, 5, 6, 7, 0, 1, 2], 0], [[4, 5, 6, 7, 0, 1, 2], 3], [[1], 0]],
        hidden=[[[1], 1], [[3, 1], 1], [[1, 3], 3], [[5, 1, 3], 5]] +
               [(lambda a: [a, R.choice(a) if R.random() < 0.7 else 10 ** 4])(rotated(n)) for n in (50, 1000, 5000, 5000)],
    ),
    # ---------------------------------------------------------------- Linked List
    dict(
        id="merge-two-sorted-lists", title="Merge Two Sorted Lists", difficulty="Easy", topic="Linked List",
        description="Splice the nodes of two sorted linked lists, `list1` and `list2`, into one sorted list and return its head.",
        constraints=["0 <= length of each list <= 50", "-100 <= Node.val <= 100", "Both lists are sorted in non-decreasing order."],
        hints=["A dummy head node saves you from special-casing the first node."],
        function={"name": "mergeTwoLists", "params": [{"name": "list1", "type": "ListNode"}, {"name": "list2", "type": "ListNode"}],
                  "returns": "ListNode"},
        ref=merge_two,
        examples=[[[1, 2, 4], [1, 3, 4]], [[], []], [[], [0]]],
        hidden=[[[5], [1, 2, 4]], [[1, 1, 1], [1, 1]], [[-3, 0], []]] + [[ll(R.randint(0, 50)), ll(R.randint(0, 50))] for _ in range(4)],
    ),
    dict(
        id="linked-list-cycle", title="Linked List Cycle", difficulty="Easy", topic="Linked List",
        description=("Does following `next` pointers from `head` ever loop back to a node you've already visited?\n\n"
                     "In the tests, `pos` is the index of the node the tail points back to (`-1` means no cycle). "
                     "`pos` is only used to build the list; your function just receives `head`.\n\nCan you do it with O(1) extra memory?"),
        constraints=["0 <= number of nodes <= 10^4", "-10^5 <= Node.val <= 10^5", "pos is -1 or a valid index"],
        hints=["Remembering visited nodes in a set works.", "For O(1) memory: a slow pointer and a fast pointer will meet inside any cycle."],
        function={"name": "hasCycle", "params": [{"name": "head", "type": "ListNode"},
                                                 {"name": "pos", "type": "int", "role": "cycle", "target": "head"}], "returns": "bool"},
        ref=has_cycle,
        examples=[[[3, 2, 0, -4], 1], [[1, 2], 0], [[1], -1]],
        hidden=[[[], -1], [[1], 0], [[1, 2], -1], [[1, 2, 3], 2]] +
               [[ints(n, -10 ** 5, 10 ** 5), p] for n, p in ((100, -1), (10 ** 4, 0), (10 ** 4, 9999), (10 ** 4, -1), (5000, 2500))],
    ),
    dict(
        id="reorder-list", title="Reorder List", difficulty="Medium", topic="Linked List",
        description=("Rearrange the list `L0 → L1 → … → Ln` into `L0 → Ln → L1 → Ln-1 → L2 → …` by relinking nodes "
                     "(don't just change the values). The function returns nothing; the grader reads the list starting from `head`."),
        constraints=["1 <= number of nodes <= 2 * 10^4", "1 <= Node.val <= 1000"],
        hints=["Find the middle (slow/fast pointers), reverse the second half, then weave the two halves together."],
        function={"name": "reorderList", "params": [{"name": "head", "type": "ListNode"}], "returns": "void", "outputArg": "head"},
        ref=reorder,
        examples=[[[1, 2, 3, 4]], [[1, 2, 3, 4, 5]]],
        hidden=[[[1]], [[1, 2]], [[1, 2, 3]]] + [[ints(n, 1, 1000)] for n in (10, 101, 2 * 10 ** 4)],
    ),
    dict(
        id="remove-nth-node-from-end-of-list", title="Remove Nth Node From End of List", difficulty="Medium", topic="Linked List",
        description="Delete the `n`-th node counting from the end of the list (`n = 1` is the last node) and return the head. Try a single pass.",
        constraints=["1 <= number of nodes <= 30", "0 <= Node.val <= 100", "1 <= n <= number of nodes"],
        hints=["Move a lead pointer n steps ahead, then advance both until the lead hits the end.", "A dummy head handles deleting the first node."],
        function={"name": "removeNthFromEnd", "params": [{"name": "head", "type": "ListNode"}, {"name": "n", "type": "int"}], "returns": "ListNode"},
        ref=remove_nth,
        examples=[[[1, 2, 3, 4, 5], 2], [[1], 1], [[1, 2], 1]],
        hidden=[[[1, 2], 2], [[1, 2, 3], 3], [[1, 2, 3], 1]] + [(lambda a: [a, R.randint(1, len(a))])(ints(R.randint(1, 30), 0, 100)) for _ in range(4)],
    ),
    # ---------------------------------------------------------------- Trees
    dict(
        id="same-tree", title="Same Tree", difficulty="Easy", topic="Trees",
        description="Return `true` if trees `p` and `q` have exactly the same shape and the same value in every matching node.",
        constraints=["0 <= number of nodes <= 100", "-10^4 <= Node.val <= 10^4"],
        hints=["Two trees match when their roots match and both pairs of subtrees match."],
        function={"name": "isSameTree", "params": [{"name": "p", "type": "TreeNode"}, {"name": "q", "type": "TreeNode"}], "returns": "bool"},
        ref=same_tree,
        examples=[[[1, 2, 3], [1, 2, 3]], [[1, 2], [1, None, 2]], [[1, 2, 1], [1, 1, 2]]],
        hidden=[[[], []], [[1], []], [[0], [0]]] + [(lambda t: [t, t])(rand_tree(n)) for n in (10, 100)] +
               [(lambda t: [t, t[:-1] + [t[-1] + 1]])(rand_tree(50))],
    ),
    dict(
        id="subtree-of-another-tree", title="Subtree of Another Tree", difficulty="Easy", topic="Trees",
        description=("Return `true` if `subRoot` appears inside `root`: some node of `root` together with **all** of its descendants "
                     "is identical to `subRoot`. A tree counts as a subtree of itself."),
        constraints=["1 <= nodes in root <= 2000", "1 <= nodes in subRoot <= 1000", "-10^4 <= Node.val <= 10^4"],
        hints=["Write an isSameTree helper, then try it at every node of root."],
        function={"name": "isSubtree", "params": [{"name": "root", "type": "TreeNode"}, {"name": "subRoot", "type": "TreeNode"}], "returns": "bool"},
        ref=is_subtree,
        examples=[[[3, 4, 5, 1, 2], [4, 1, 2]], [[3, 4, 5, 1, 2, None, None, None, None, 0], [4, 1, 2]]],
        hidden=[[[1], [1]], [[1, 1], [1]], [[1, 2, 3], [1, 2]], [[12], [2]], [[3, 4, 5, 1, None, 2], [3, 1, 2]]] +
               [(lambda t: [t, S((lambda n: n.left or n)(T(t)))])(rand_tree(n, 0, 3)) for n in (30, 2000)] +
               [[rand_tree(2000, 0, 1), rand_tree(10, 0, 1)]],
    ),
    dict(
        id="lowest-common-ancestor-of-a-binary-search-tree", title="Lowest Common Ancestor of a Binary Search Tree",
        difficulty="Medium", topic="Trees",
        description=("`root` is a binary search tree with distinct values, and `p` and `q` are two of its nodes. "
                     "Return their lowest common ancestor: the deepest node that has both `p` and `q` as descendants "
                     "(a node is a descendant of itself).\n\nIn the tests, `p` and `q` are written as node values; "
                     "your function receives the actual nodes. The grader prints the subtree rooted at the node you return."),
        constraints=["2 <= number of nodes <= 10^5", "-10^9 <= Node.val <= 10^9", "All values are distinct; p != q; both are in the tree."],
        hints=["If both values are smaller than the current node, the answer is in the left subtree; both larger, the right.",
               "Otherwise they split here, so this node is the answer."],
        function={"name": "lowestCommonAncestor", "params": [
            {"name": "root", "type": "TreeNode"},
            {"name": "p", "type": "TreeNode", "role": "nodeIn", "target": "root"},
            {"name": "q", "type": "TreeNode", "role": "nodeIn", "target": "root"}], "returns": "TreeNode"},
        ref=lca_bst,
        examples=[[[6, 2, 8, 0, 4, 7, 9, None, None, 3, 5], 2, 8], [[6, 2, 8, 0, 4, 7, 9, None, None, 3, 5], 2, 4], [[2, 1], 2, 1]],
        hidden=[[[2, None, 3], 3, 2], [[5, 3, 6, 2, 4, None, None, 1], 1, 4]] +
               [(lambda t: [t] + R.sample([x for x in t if x is not None], 2))(rand_bst(n)) for n in (20, 500, 5000)],
    ),
    dict(
        id="binary-tree-level-order-traversal", title="Binary Tree Level Order Traversal", difficulty="Medium", topic="Trees",
        description="Return the values of the tree level by level: a list of levels, each listing its node values from left to right.",
        constraints=["0 <= number of nodes <= 2000", "-1000 <= Node.val <= 1000"],
        hints=["Breadth-first search with a queue. Process one whole level per outer iteration."],
        function={"name": "levelOrder", "params": [{"name": "root", "type": "TreeNode"}], "returns": "List<List<int>>"},
        ref=level_order,
        examples=[[[3, 9, 20, None, None, 15, 7]], [[1]], [[]]],
        hidden=[[[1, 2]], [[1, None, 2, None, 3]]] + [[rand_tree(n, -1000, 1000)] for n in (15, 300, 2000)],
    ),
    dict(
        id="validate-binary-search-tree", title="Validate Binary Search Tree", difficulty="Medium", topic="Trees",
        description=("Is the tree a valid binary search tree? Every value in a node's left subtree must be strictly less than the "
                     "node, every value in its right subtree strictly greater, and both subtrees must themselves be valid BSTs."),
        constraints=["1 <= number of nodes <= 10^4", "-2^31 <= Node.val <= 2^31 - 1"],
        hints=["Checking each node against only its children isn't enough.", "Pass down the (low, high) range each node must fall in. Watch out for the 32-bit extremes."],
        function={"name": "isValidBST", "params": [{"name": "root", "type": "TreeNode"}], "returns": "bool"},
        ref=is_valid_bst,
        examples=[[[2, 1, 3]], [[5, 1, 4, None, None, 3, 6]]],
        hidden=[[[1]], [[1, 1]], [[5, 4, 6, None, None, 3, 7]], [[2147483647]], [[-2147483648, None, 2147483647]],
                [[2147483647, -2147483648]], [[0, -1]], [rand_bst(1000)], [rand_bst(10 ** 4)],
                [(lambda t: [x if x is None or R.random() > 0.002 else x + 1 for x in t])(rand_bst(3000))]],
    ),
    dict(
        id="kth-smallest-element-in-a-bst", title="Kth Smallest Element in a BST", difficulty="Medium", topic="Trees",
        description="Return the `k`-th smallest value (counting from 1) in the binary search tree rooted at `root`.",
        constraints=["1 <= k <= number of nodes <= 10^4", "0 <= Node.val <= 10^4"],
        hints=["An in-order traversal visits a BST's values in sorted order.", "Stop as soon as you've visited k nodes."],
        function={"name": "kthSmallest", "params": [{"name": "root", "type": "TreeNode"}, {"name": "k", "type": "int"}], "returns": "int"},
        ref=kth_smallest,
        examples=[[[3, 1, 4, None, 2], 1], [[5, 3, 6, 2, 4, None, None, 1], 3]],
        hidden=[[[1], 1], [[2, 1], 2]] + [(lambda t: [t, R.randint(1, sum(x is not None for x in t))])(rand_bst(n, 0, 10 ** 4)) for n in (10, 500, 10 ** 4)],
    ),
    dict(
        id="construct-binary-tree-from-preorder-and-inorder-traversal",
        title="Construct Binary Tree from Preorder and Inorder Traversal", difficulty="Medium", topic="Trees",
        description="`preorder` and `inorder` are the preorder and inorder traversals of the same tree with unique values. Rebuild the tree and return its root.",
        constraints=["1 <= preorder.length <= 3000", "inorder.length == preorder.length", "-3000 <= values <= 3000, all unique"],
        hints=["preorder[0] is the root. Find it in inorder: everything left of it is the left subtree.",
               "A value -> index map makes each lookup O(1)."],
        function={"name": "buildTree", "params": [{"name": "preorder", "type": "int[]"}, {"name": "inorder", "type": "int[]"}], "returns": "TreeNode"},
        ref=build_tree,
        examples=[[[3, 9, 20, 15, 7], [9, 3, 15, 20, 7]], [[-1], [-1]]],
        hidden=[[[1, 2], [2, 1]], [[1, 2], [1, 2]], [[1, 2, 3], [3, 2, 1]]] +
               [(lambda root: [pre(root, []), inorder(root, [])])(T(rand_tree_shape(R.sample(range(-3000, 3001), n))))
                for n in (20, 400, 3000)],
    ),
    # ---------------------------------------------------------------- Tries
    dict(
        id="implement-trie-prefix-tree", title="Implement Trie (Prefix Tree)", difficulty="Medium", topic="Tries",
        description=("Build a `Trie` class:\n\n"
                     "- `Trie()` creates an empty trie.\n"
                     "- `insert(word)` adds `word`.\n"
                     "- `search(word)` returns `true` if `word` was inserted before.\n"
                     "- `startsWith(prefix)` returns `true` if some inserted word starts with `prefix`.\n\n"
                     "Tests are a list of operations plus their arguments, LeetCode style. The expected output lists each call's "
                     "return value (`null` for the constructor and `insert`)."),
        constraints=["1 <= word.length, prefix.length <= 2000", "Words contain lowercase English letters", "At most 3 * 10^4 calls"],
        hints=["Each node holds up to 26 children and an end-of-word flag.", "search and startsWith walk the same path; they differ only in the final check."],
        function={"class": "Trie", "ctor": [], "methods": [
            {"name": "insert", "params": [{"name": "word", "type": "string"}], "returns": "void"},
            {"name": "search", "params": [{"name": "word", "type": "string"}], "returns": "bool", "mut": False},
            {"name": "startsWith", "params": [{"name": "prefix", "type": "string"}], "returns": "bool", "mut": False}]},
        ref=trie_ops,
        examples=[[["Trie", "insert", "search", "search", "startsWith", "insert", "search"],
                   [[], ["apple"], ["apple"], ["app"], ["app"], ["app"], ["app"]]]],
        hidden=[[["Trie", "search", "startsWith"], [[], ["a"], ["a"]]], [["Trie", "insert", "insert", "search", "search"], [[], ["ab"], ["ab"], ["ab"], ["a"]]]] +
               [trie_case(n) for n in (30, 200, 500)] + [trie_case(300, "abcdefghijklmnopqrstuvwxyz", 12)],
    ),
    dict(
        id="design-add-and-search-words-data-structure", title="Design Add and Search Words Data Structure", difficulty="Medium",
        topic="Tries",
        description=("Build a `WordDictionary`:\n\n"
                     "- `addWord(word)` stores `word`.\n"
                     "- `search(word)` returns `true` if any stored word matches. In the query, `.` matches any single letter.\n\n"
                     "Tests are a list of operations plus their arguments; the expected output lists each call's return value."),
        constraints=["1 <= word.length <= 25", "Stored words are lowercase letters", "Queries have at most 2 dots", "At most 10^4 calls"],
        hints=["Store words in a trie.", "On a `.`, try every child (DFS); on a letter, follow just that one child."],
        function={"class": "WordDictionary", "ctor": [], "methods": [
            {"name": "addWord", "params": [{"name": "word", "type": "string"}], "returns": "void"},
            {"name": "search", "params": [{"name": "word", "type": "string"}], "returns": "bool", "mut": False}]},
        ref=word_dict_ops,
        examples=[[["WordDictionary", "addWord", "addWord", "addWord", "search", "search", "search", "search"],
                   [[], ["bad"], ["dad"], ["mad"], ["pad"], ["bad"], [".ad"], ["b.."]]]],
        hidden=[[["WordDictionary", "search"], [[], ["."]]], [["WordDictionary", "addWord", "search", "search", "search"], [[], ["a"], ["."], ["a."], [".."]]]] +
               [word_dict_case(n) for n in (40, 300, 600)],
    ),
    # ---------------------------------------------------------------- Backtracking
    dict(
        id="combination-sum", title="Combination Sum", difficulty="Medium", topic="Backtracking",
        description=("`candidates` holds distinct positive integers. List every combination of them that adds up to `target`. "
                     "Each number can be used any number of times. Two combinations are different if some number is used a "
                     "different number of times. Return them in any order."),
        constraints=["1 <= candidates.length <= 30", "2 <= candidates[i] <= 40, all distinct", "1 <= target <= 40",
                     "Fewer than 150 combinations exist."],
        hints=["Backtrack: choose a candidate, recurse with the remaining target, undo.",
               "Only allow candidates at or after the current index so each combination is built once."],
        function={"name": "combinationSum", "params": [{"name": "candidates", "type": "int[]"}, {"name": "target", "type": "int"}],
                  "returns": "List<List<int>>"},
        compare="unordered_deep", ref=combination_sum,
        examples=[[[2, 3, 6, 7], 7], [[2, 3, 5], 8], [[2], 1]],
        hidden=[[[7, 3, 2], 18], [[8, 7, 4, 3], 11], [[7, 6, 3, 5, 4], 9], [[5, 10, 8, 4, 3, 12, 9], 27], [list(range(11, 41)), 40]],
    ),
    dict(
        id="word-search", title="Word Search", difficulty="Medium", topic="Backtracking",
        description=("Can `word` be spelled by walking through `board`, moving up, down, left or right one cell at a time, "
                     "without reusing a cell?"),
        constraints=["1 <= rows, cols <= 6", "1 <= word.length <= 15", "board and word contain English letters"],
        hints=["Start a DFS from every cell that matches word[0].", "Mark a cell as used while it's on your current path, and unmark it when you backtrack."],
        function={"name": "exist", "params": [{"name": "board", "type": "char[][]"}, {"name": "word", "type": "string"}], "returns": "bool"},
        ref=word_exist,
        examples=[[[["A", "B", "C", "E"], ["S", "F", "C", "S"], ["A", "D", "E", "E"]], "ABCCED"],
                  [[["A", "B", "C", "E"], ["S", "F", "C", "S"], ["A", "D", "E", "E"]], "SEE"],
                  [[["A", "B", "C", "E"], ["S", "F", "C", "S"], ["A", "D", "E", "E"]], "ABCB"]],
        hidden=[[[["a"]], "a"], [[["a", "b"]], "ba"], [[["a", "a"]], "aaa"], [[["A"] * 6 for _ in range(6)], "AAAAAAAAAAAAAAB"]] +
               [board_case(h, w, n) for h, w, n in ((3, 3, 5), (5, 5, 8), (6, 6, 12), (6, 6, 15))],
    ),
    # ---------------------------------------------------------------- Graphs
    dict(
        id="clone-graph", title="Clone Graph", difficulty="Medium", topic="Graphs",
        description=("You get a reference to one node of a connected undirected graph. Each `Node` has a `val` and a list of "
                     "`neighbors`. Return a **deep copy** of the whole graph: brand-new nodes with the same values and the same "
                     "connections.\n\nIn the tests the graph is written as an adjacency list: entry `i` lists the neighbors of the "
                     "node with value `i + 1`, and you receive node 1. Returning any of the original nodes fails."),
        constraints=["0 <= number of nodes <= 100", "Node.val is unique and equals its 1-based position", "No repeated edges or self-loops"],
        hints=["Keep a map from original node to its copy.", "DFS or BFS: create a node's copy the first time you see it, then wire up neighbors."],
        function={"name": "cloneGraph", "params": [{"name": "node", "type": "Node"}], "returns": "Node"},
        ref=clone_graph,
        examples=[[[[2, 4], [1, 3], [2, 4], [1, 3]]], [[[]]], [[]]],
        hidden=[[[[2], [1]]], [[[2, 3], [1, 3], [1, 2]]]] + [graph_case(n, p) for n, p in ((10, 0.3), (50, 0.1), (100, 0.05))],
    ),
    dict(
        id="pacific-atlantic-water-flow", title="Pacific Atlantic Water Flow", difficulty="Medium", topic="Graphs",
        description=("`heights[r][c]` is the height of each cell on an island. The Pacific touches the top and left edges; the "
                     "Atlantic touches the bottom and right edges. Rain flows from a cell to a neighbor (up, down, left, right) "
                     "whose height is less than or equal to its own.\n\nReturn every `[r, c]` from which water can reach **both** "
                     "oceans, in any order."),
        constraints=["1 <= rows, cols <= 200", "0 <= heights[r][c] <= 10^5"],
        hints=["Flip it around: start from each ocean's edge and climb uphill (to neighbors at least as high).",
               "The answer is the cells both searches reach."],
        function={"name": "pacificAtlantic", "params": [{"name": "heights", "type": "int[][]"}], "returns": "List<List<int>>"},
        compare="unordered", ref=pacific_atlantic,
        examples=[[[[1, 2, 2, 3, 5], [3, 2, 3, 4, 4], [2, 4, 5, 3, 1], [6, 7, 1, 4, 5], [5, 1, 1, 2, 4]]], [[[1]]]],
        hidden=[[[[1, 2], [4, 3]]], [[[3, 3, 3], [3, 1, 3], [0, 2, 4]]]] +
               [[[ints(w, 0, mx) for _ in range(h)]] for h, w, mx in ((10, 10, 5), (50, 40, 20), (200, 200, 10 ** 5), (120, 150, 3))],
    ),
    dict(
        id="course-schedule", title="Course Schedule", difficulty="Medium", topic="Graphs",
        description=("There are `numCourses` courses labeled `0` to `numCourses - 1`. Each pair `[a, b]` in `prerequisites` "
                     "means you must take `b` before `a`. Can you finish every course?"),
        constraints=["1 <= numCourses <= 2000", "0 <= prerequisites.length <= 5000", "All pairs are distinct"],
        hints=["You're stuck exactly when the prerequisites contain a cycle.",
               "Kahn's algorithm: repeatedly take a course with no remaining prerequisites. Or DFS with three node colors."],
        function={"name": "canFinish", "params": [{"name": "numCourses", "type": "int"}, {"name": "prerequisites", "type": "int[][]"}],
                  "returns": "bool"},
        ref=can_finish,
        examples=[[2, [[1, 0]]], [2, [[1, 0], [0, 1]]]],
        hidden=[[1, []], [3, [[0, 1], [1, 2], [2, 0]]], [4, [[1, 0], [2, 0], [3, 1], [3, 2]]], [2, []]] +
               [courses_case(n, m, a) for n, m, a in ((20, 30, True), (20, 40, False), (2000, 5000, True), (2000, 5000, False))],
    ),
    dict(
        id="number-of-connected-components-in-an-undirected-graph", title="Number of Connected Components in an Undirected Graph",
        difficulty="Medium", topic="Graphs",
        description="A graph has `n` nodes labeled `0` to `n - 1` and the undirected `edges` listed. How many connected components does it have?",
        constraints=["1 <= n <= 2000", "0 <= edges.length <= 5000", "No repeated edges or self-loops"],
        hints=["DFS from every unvisited node and count how many times you start one.", "Or union-find: every successful union merges two components."],
        function={"name": "countComponents", "params": [{"name": "n", "type": "int"}, {"name": "edges", "type": "int[][]"}], "returns": "int"},
        ref=count_components,
        examples=[[5, [[0, 1], [1, 2], [3, 4]]], [5, [[0, 1], [1, 2], [2, 3], [3, 4]]]],
        hidden=[[1, []], [4, []], [3, [[0, 2]]]] + [edges_case(n, m) for n, m in ((30, 10), (2000, 1000), (2000, 5000))],
    ),
    dict(
        id="graph-valid-tree", title="Graph Valid Tree", difficulty="Medium", topic="Graphs",
        description="Do the undirected `edges` on nodes `0` to `n - 1` form a valid tree, meaning every node is connected and there are no cycles?",
        constraints=["1 <= n <= 2000", "0 <= edges.length <= 5000", "No repeated edges or self-loops"],
        hints=["A tree on n nodes has exactly n - 1 edges.", "With n - 1 edges, it's a tree exactly when it's connected."],
        function={"name": "validTree", "params": [{"name": "n", "type": "int"}, {"name": "edges", "type": "int[][]"}], "returns": "bool"},
        ref=valid_tree,
        examples=[[5, [[0, 1], [0, 2], [0, 3], [1, 4]]], [5, [[0, 1], [1, 2], [2, 3], [1, 3], [1, 4]]]],
        hidden=[[1, []], [2, []], [4, [[0, 1], [2, 3]]], [3, [[0, 1], [1, 2], [2, 0]]]] +
               [edges_case(n, 0, tree=True) for n in (50, 2000)] + [edges_case(2000, 1999), edges_case(30, 29)],
    ),
    # ---------------------------------------------------------------- 1-D DP
    dict(
        id="house-robber", title="House Robber", difficulty="Medium", topic="1-D Dynamic Programming",
        description=("Houses along a street hold `nums[i]` dollars. Robbing two **adjacent** houses trips the alarm. "
                     "What's the most you can take?"),
        constraints=["1 <= nums.length <= 100", "0 <= nums[i] <= 400"],
        hints=["best(i) = max(best(i-1), best(i-2) + nums[i])", "You only need the last two values."],
        function={"name": "rob", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=rob,
        examples=[[[1, 2, 3, 1]], [[2, 7, 9, 3, 1]]],
        hidden=[[[5]], [[2, 1]], [[2, 1, 1, 2]], [[0, 0, 0]]] + [[ints(n, 0, 400)] for n in (10, 100, 100)],
    ),
    dict(
        id="house-robber-ii", title="House Robber II", difficulty="Medium", topic="1-D Dynamic Programming",
        description=("Same rules as House Robber, but the houses stand in a **circle**: the first and last house are neighbors. "
                     "Return the most you can rob without hitting two adjacent houses."),
        constraints=["1 <= nums.length <= 100", "0 <= nums[i] <= 1000"],
        hints=["You can't rob both the first and the last house.", "Solve the straight-line version twice: without the first house, and without the last."],
        function={"name": "rob", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=rob2,
        examples=[[[2, 3, 2]], [[1, 2, 3, 1]], [[1, 2, 3]]],
        hidden=[[[7]], [[1, 5]], [[200, 3, 140, 20, 10]], [[0, 0]]] + [[ints(n, 0, 1000)] for n in (10, 100, 100)],
    ),
    dict(
        id="longest-palindromic-substring", title="Longest Palindromic Substring", difficulty="Medium", topic="1-D Dynamic Programming",
        description="Return the longest contiguous substring of `s` that reads the same forwards and backwards. If several tie, any one of them is accepted.",
        constraints=["1 <= s.length <= 1000", "s contains digits and English letters"],
        hints=["Every palindrome has a center: a character, or the gap between two characters.", "Expand outwards from all 2n - 1 centers."],
        function={"name": "longestPalindrome", "params": [{"name": "s", "type": "string"}], "returns": "string"},
        checker="longest_palindrome", ref=longest_pal,
        examples=[["babad"], ["cbbd"]],
        hidden=[["a"], ["ac"], ["aaaa"], ["abacdfgdcaba"], ["forgeeksskeegfor"]] +
               [["".join(R.choice("ab") for _ in range(1000))], ["".join(R.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(1000))],
                ["x" * 1000]],
    ),
    dict(
        id="palindromic-substrings", title="Palindromic Substrings", difficulty="Medium", topic="1-D Dynamic Programming",
        description="Count the substrings of `s` that are palindromes. Substrings at different positions count separately even if they're equal.",
        constraints=["1 <= s.length <= 1000", "s contains lowercase English letters"],
        hints=["Expand around each of the 2n - 1 centers and count every successful step."],
        function={"name": "countSubstrings", "params": [{"name": "s", "type": "string"}], "returns": "int"},
        ref=count_pal,
        examples=[["abc"], ["aaa"]],
        hidden=[["a"], ["ab"], ["aba"], ["abba"]] + [["".join(R.choice("ab") for _ in range(1000))], ["z" * 1000],
                                                       ["".join(R.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(1000))]],
    ),
    dict(
        id="decode-ways", title="Decode Ways", difficulty="Medium", topic="1-D Dynamic Programming",
        description=("Letters were encoded as numbers: `A` → `1`, `B` → `2`, …, `Z` → `26`. Given the digit string `s`, "
                     "count the ways to split it back into letters. A piece can't have a leading zero (`06` is invalid). "
                     "The answer fits in a 32-bit integer."),
        constraints=["1 <= s.length <= 100", "s contains only digits"],
        hints=["ways(i) = ways(i-1) if s[i] isn't '0', plus ways(i-2) if s[i-1..i] is between 10 and 26."],
        function={"name": "numDecodings", "params": [{"name": "s", "type": "string"}], "returns": "int"},
        ref=num_decodings,
        examples=[["12"], ["226"], ["06"]],
        hidden=[["0"], ["10"], ["100"], ["27"], ["2101"], ["1123"], ["301"]] + [decode_case(n) for n in (20, 40)] + [["1" * 45]],
    ),
    dict(
        id="maximum-product-subarray", title="Maximum Product Subarray", difficulty="Medium", topic="1-D Dynamic Programming",
        description="Find the contiguous, non-empty subarray of `nums` with the largest product and return that product. The answer fits in a 32-bit integer.",
        constraints=["1 <= nums.length <= 2 * 10^4", "-10 <= nums[i] <= 10", "Every subarray product fits in a 32-bit integer"],
        hints=["A negative number turns the smallest product into the largest.", "Track both the max and the min product ending at each position."],
        function={"name": "maxProduct", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=max_product,
        examples=[[[2, 3, -2, 4]], [[-2, 0, -1]]],
        hidden=[[[-2]], [[-2, 3, -4]], [[0, 2]], [[-1, -1]], [[3, -1, 4]],
                [[R.choice([-2, -1, 1, 2, 0, 0]) for _ in range(30)]], [prod_case(2 * 10 ** 4)]],
    ),
    dict(
        id="word-break", title="Word Break", difficulty="Medium", topic="1-D Dynamic Programming",
        description="Can `s` be split into a sequence of one or more words from `wordDict`? Words may be reused.",
        constraints=["1 <= s.length <= 300", "1 <= wordDict.length <= 1000", "1 <= wordDict[i].length <= 20", "All words are distinct lowercase strings"],
        hints=["ok[i] = true if some ok[j] is true and s[j:i] is a word.", "Only look back as far as the longest word."],
        function={"name": "wordBreak", "params": [{"name": "s", "type": "string"}, {"name": "wordDict", "type": "List<string>"}], "returns": "bool"},
        ref=word_break,
        examples=[["leetcode", ["leet", "code"]], ["applepenapple", ["apple", "pen"]], ["catsandog", ["cats", "dog", "sand", "and", "cat"]]],
        hidden=[["a", ["b"]], ["aaaaaaa", ["aaaa", "aaa"]], ["cars", ["car", "ca", "rs"]],
                ["a" * 150 + "b", ["a", "aa", "aaa", "aaaa", "aaaaa", "aaaaaa"]]] + [wb_case(n, l, ok) for n, l, ok in ((10, 50, True), (30, 300, True), (30, 300, False))],
    ),
    dict(
        id="longest-increasing-subsequence", title="Longest Increasing Subsequence", difficulty="Medium", topic="1-D Dynamic Programming",
        description="Return the length of the longest **strictly** increasing subsequence of `nums` (elements in order, not necessarily adjacent).",
        constraints=["1 <= nums.length <= 2500", "-10^4 <= nums[i] <= 10^4"],
        hints=["O(n^2): lis[i] = 1 + max lis[j] over j < i with nums[j] < nums[i].",
               "O(n log n): keep the smallest possible tail for each length and binary-search where each number goes."],
        function={"name": "lengthOfLIS", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=lis,
        examples=[[[10, 9, 2, 5, 3, 7, 101, 18]], [[0, 1, 0, 3, 2, 3]], [[7, 7, 7, 7, 7, 7, 7]]],
        hidden=[[[1]], [[4, 10, 4, 3, 8, 9]], [[3, 2, 1]]] + [[ints(n, -10 ** 4, 10 ** 4)] for n in (100, 2500)] + [[list(range(2500))]],
    ),
    # ---------------------------------------------------------------- 2-D DP
    dict(
        id="unique-paths", title="Unique Paths", difficulty="Medium", topic="2-D Dynamic Programming",
        description="A robot starts in the top-left cell of an `m x n` grid and may only move right or down. How many different paths reach the bottom-right cell?",
        constraints=["1 <= m, n <= 100", "The answer is at most 2 * 10^9"],
        hints=["paths(r, c) = paths(r-1, c) + paths(r, c-1)", "One row of the table is enough. (There's also a closed-form combinatorics answer.)"],
        function={"name": "uniquePaths", "params": [{"name": "m", "type": "int"}, {"name": "n", "type": "int"}], "returns": "int"},
        ref=unique_paths,
        examples=[[3, 7], [3, 2]],
        hidden=[[1, 1], [1, 100], [100, 1], [10, 10], [23, 12], [17, 17], [51, 9]],
    ),
    dict(
        id="longest-common-subsequence", title="Longest Common Subsequence", difficulty="Medium", topic="2-D Dynamic Programming",
        description="Return the length of the longest sequence of characters that appears, in order but not necessarily contiguously, in both `text1` and `text2`.",
        constraints=["1 <= text1.length, text2.length <= 1000", "Lowercase English letters only"],
        hints=["dp[i][j] = dp[i-1][j-1] + 1 if the characters match, otherwise max(dp[i-1][j], dp[i][j-1])."],
        function={"name": "longestCommonSubsequence", "params": [{"name": "text1", "type": "string"}, {"name": "text2", "type": "string"}],
                  "returns": "int"},
        ref=lcs,
        examples=[["abcde", "ace"], ["abc", "abc"], ["abc", "def"]],
        hidden=[["a", "a"], ["a", "b"], ["bsbininm", "jmjkbkjkv"], ["oxcpqrsvwf", "shmtulqrypy"]] +
               [["".join(R.choice("abcd") for _ in range(a)), "".join(R.choice("abcd") for _ in range(b))] for a, b in ((100, 80), (1000, 1000))],
    ),
    # ---------------------------------------------------------------- Greedy
    dict(
        id="maximum-subarray", title="Maximum Subarray", difficulty="Medium", topic="Greedy",
        description="Return the largest sum of any non-empty contiguous subarray of `nums`.",
        constraints=["1 <= nums.length <= 10^5", "-10^4 <= nums[i] <= 10^4"],
        hints=["Kadane: at each step either extend the current run or start fresh at this element."],
        function={"name": "maxSubArray", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=max_subarray,
        examples=[[[-2, 1, -3, 4, -1, 2, 1, -5, 4]], [[1]], [[5, 4, -1, 7, 8]]],
        hidden=[[[-1]], [[-3, -2, -5]], [[0, -1, 0]]] + [[ints(n, -10 ** 4, 10 ** 4)] for n in (100, 10 ** 5)],
    ),
    dict(
        id="jump-game", title="Jump Game", difficulty="Medium", topic="Greedy",
        description="You start at index 0. From index `i` you may jump forward up to `nums[i]` positions. Can you reach the last index?",
        constraints=["1 <= nums.length <= 10^4", "0 <= nums[i] <= 10^5"],
        hints=["Track the farthest index reachable so far. If you ever stand beyond it, you're stuck."],
        function={"name": "canJump", "params": [{"name": "nums", "type": "int[]"}], "returns": "bool"},
        ref=can_jump,
        examples=[[[2, 3, 1, 1, 4]], [[3, 2, 1, 0, 4]]],
        hidden=[[[0]], [[0, 1]], [[1, 0]], [[2, 0, 0]], [[1, 1, 0, 1]]] + [[ints(10 ** 4, 0, 3)], [[1] * 9999 + [0]], [[2] * 5000 + [0, 0] + [3] * 4998]],
    ),
    # ---------------------------------------------------------------- Intervals
    dict(
        id="insert-interval", title="Insert Interval", difficulty="Medium", topic="Intervals",
        description=("`intervals` is sorted by start and non-overlapping. Insert `newInterval`, merging wherever it overlaps, "
                     "and return the resulting sorted, non-overlapping list. Intervals that touch (end == start) are merged."),
        constraints=["0 <= intervals.length <= 10^4", "0 <= start <= end <= 10^5"],
        hints=["Three phases: copy intervals that end before the new one, merge everything that overlaps it, copy the rest."],
        function={"name": "insert", "params": [{"name": "intervals", "type": "int[][]"}, {"name": "newInterval", "type": "int[]"}],
                  "returns": "int[][]"},
        ref=insert_interval,
        examples=[[[[1, 3], [6, 9]], [2, 5]], [[[1, 2], [3, 5], [6, 7], [8, 10], [12, 16]], [4, 8]]],
        hidden=[[[], [5, 7]], [[[1, 5]], [2, 3]], [[[1, 5]], [6, 8]], [[[3, 5]], [0, 1]], [[[1, 5]], [5, 7]]] +
               [[sorted_disjoint(n), sorted(R.sample(range(10 ** 5), 2))] for n in (10, 1000, 10 ** 4)],
    ),
    dict(
        id="non-overlapping-intervals", title="Non-overlapping Intervals", difficulty="Medium", topic="Intervals",
        description="Remove as few intervals as possible so that the rest don't overlap. Intervals that only touch, like `[1,2]` and `[2,3]`, are fine. Return how many you removed.",
        constraints=["1 <= intervals.length <= 10^5", "-5 * 10^4 <= start < end <= 5 * 10^4"],
        hints=["Greedy: sort by end time and always keep the interval that finishes first."],
        function={"name": "eraseOverlapIntervals", "params": [{"name": "intervals", "type": "int[][]"}], "returns": "int"},
        ref=erase_overlap,
        examples=[[[[1, 2], [2, 3], [3, 4], [1, 3]]], [[[1, 2], [1, 2], [1, 2]]], [[[1, 2], [2, 3]]]],
        hidden=[[[[0, 1]]], [[[1, 100], [11, 22], [1, 11], [2, 12]]], [[[-5, -1], [-3, 2]]]] + [meetings_case(n, 49800) for n in (50, 10 ** 4)],
    ),
    dict(
        id="meeting-rooms", title="Meeting Rooms", difficulty="Easy", topic="Intervals",
        description="Each `[start, end]` in `intervals` is a meeting. Can one person attend all of them? A meeting ending at time t doesn't clash with one starting at t.",
        constraints=["0 <= intervals.length <= 10^4", "0 <= start < end <= 10^6"],
        hints=["Sort by start time, then check each meeting against the previous one."],
        function={"name": "canAttendMeetings", "params": [{"name": "intervals", "type": "int[][]"}], "returns": "bool"},
        ref=can_attend,
        examples=[[[[0, 30], [5, 10], [15, 20]]], [[[7, 10], [2, 4]]]],
        hidden=[[[]], [[[1, 2]]], [[[1, 5], [5, 8]]], [[[5, 8], [6, 8]]]] +
               [[sorted_disjoint(200)[::-1]], meetings_case(10 ** 4, 10 ** 6), [(lambda a: (R.shuffle(a), a)[1])(sorted_disjoint(5000))]],
    ),
    dict(
        id="meeting-rooms-ii", title="Meeting Rooms II", difficulty="Medium", topic="Intervals",
        description="Each `[start, end]` in `intervals` is a meeting. What's the minimum number of rooms needed so every meeting has one? A room freed at time t can host a meeting starting at t.",
        constraints=["1 <= intervals.length <= 10^4", "0 <= start < end <= 10^6"],
        hints=["Sort the start times and the end times separately and sweep both.", "Or keep a min-heap of end times for the rooms in use."],
        function={"name": "minMeetingRooms", "params": [{"name": "intervals", "type": "int[][]"}], "returns": "int"},
        ref=min_rooms,
        examples=[[[[0, 30], [5, 10], [15, 20]]], [[[7, 10], [2, 4]]]],
        hidden=[[[[1, 2]]], [[[1, 5], [5, 8]]], [[[1, 10], [2, 9], [3, 8]]]] + [meetings_case(n, s) for n, s in ((50, 300), (10 ** 4, 10 ** 6), (10 ** 4, 2000))],
    ),
    # ---------------------------------------------------------------- Math & Geometry
    dict(
        id="spiral-matrix", title="Spiral Matrix", difficulty="Medium", topic="Math & Geometry",
        description="Return all elements of the `m x n` `matrix` in clockwise spiral order, starting at the top-left corner.",
        constraints=["1 <= m, n <= 10", "-100 <= matrix[i][j] <= 100"],
        hints=["Keep four boundaries (top, bottom, left, right) and shrink one after walking each side."],
        function={"name": "spiralOrder", "params": [{"name": "matrix", "type": "int[][]"}], "returns": "List<int>"},
        ref=spiral,
        examples=[[[[1, 2, 3], [4, 5, 6], [7, 8, 9]]], [[[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]]]],
        hidden=[[[[7]]], [[[1, 2, 3]]], [[[1], [2], [3]]], [[[1, 2], [3, 4]]]] + [[[ints(w, -100, 100) for _ in range(h)]] for h, w in ((10, 10), (7, 3), (2, 9))],
    ),
    dict(
        id="set-matrix-zeroes", title="Set Matrix Zeroes", difficulty="Medium", topic="Math & Geometry",
        description=("Wherever `matrix` has a `0`, set that element's entire row and column to `0`. Do it **in place**; "
                     "the function returns nothing. Can you use only O(1) extra space?"),
        constraints=["1 <= m, n <= 200", "-2^31 <= matrix[i][j] <= 2^31 - 1"],
        hints=["Record which rows and columns need zeroing before changing anything.",
               "For O(1) space, use the first row and column as those markers (and remember separately whether they had zeros themselves)."],
        function={"name": "setZeroes", "params": [{"name": "matrix", "type": "int[][]"}], "returns": "void", "outputArg": "matrix"},
        ref=set_zeroes,
        examples=[[[[1, 1, 1], [1, 0, 1], [1, 1, 1]]], [[[0, 1, 2, 0], [3, 4, 5, 2], [1, 3, 1, 5]]]],
        hidden=[[[[0]]], [[[1]]], [[[1, 0]]], [[[1], [0]]], [[[-2147483648, 2147483647], [0, 5]]]] +
               [[[[R.choice([0] + [1] * 30 + [-7, 9]) for _ in range(w)] for _ in range(h)]] for h, w in ((10, 10), (200, 200), (50, 3))],
    ),
    # ---------------------------------------------------------------- Bit Manipulation
    dict(
        id="number-of-1-bits", title="Number of 1 Bits", difficulty="Easy", topic="Bit Manipulation",
        description="Return how many bits are set to `1` in the binary representation of the positive integer `n`.",
        constraints=["1 <= n <= 2^31 - 1"],
        hints=["n & (n - 1) clears the lowest set bit. Count how many times you can do that."],
        function={"name": "hammingWeight", "params": [{"name": "n", "type": "int"}], "returns": "int"},
        ref=hamming,
        examples=[[11], [128], [2147483645]],
        hidden=[[1], [2], [3], [2147483647], [1 << 30], [123456789]] + [[R.randint(1, 2 ** 31 - 1)] for _ in range(4)],
    ),
    dict(
        id="counting-bits", title="Counting Bits", difficulty="Easy", topic="Bit Manipulation",
        description="Return an array `ans` of length `n + 1` where `ans[i]` is the number of `1` bits in `i`. Try for O(n) without a built-in popcount.",
        constraints=["0 <= n <= 10^5"],
        hints=["ans[i] = ans[i >> 1] + (i & 1)"],
        function={"name": "countBits", "params": [{"name": "n", "type": "int"}], "returns": "int[]"},
        ref=count_bits,
        examples=[[2], [5]],
        hidden=[[0], [1], [16], [1000], [10 ** 5]],
    ),
    dict(
        id="reverse-bits", title="Reverse Bits", difficulty="Easy", topic="Bit Manipulation",
        description=("Treat `n` as a 32-bit pattern and reverse the order of its bits: bit 0 swaps with bit 31, bit 1 with bit 30, "
                     "and so on. Return the result. (`n` is even, so the reversed value always fits in a signed 32-bit integer.)"),
        constraints=["0 <= n <= 2^31 - 2", "n is even"],
        hints=["Shift the answer left and n right 32 times, moving n's lowest bit into the answer each time."],
        function={"name": "reverseBits", "params": [{"name": "n", "type": "int"}], "returns": "int"},
        ref=reverse_bits,
        examples=[[43261596], [2147483644]],
        hidden=[[0], [2], [1 << 30], [2147483646], [123456788]] + [[R.randrange(0, 2 ** 31 - 1, 2)] for _ in range(4)],
    ),
    dict(
        id="missing-number", title="Missing Number", difficulty="Easy", topic="Bit Manipulation",
        description="`nums` holds `n` distinct numbers taken from `0, 1, …, n`, so exactly one number in that range is missing. Return it, using O(1) extra space.",
        constraints=["1 <= n <= 10^4", "0 <= nums[i] <= n, all distinct"],
        hints=["The sum of 0..n is n(n+1)/2.", "Or XOR every index and every value: pairs cancel and only the missing number survives."],
        function={"name": "missingNumber", "params": [{"name": "nums", "type": "int[]"}], "returns": "int"},
        ref=missing_number,
        examples=[[[3, 0, 1]], [[0, 1]], [[9, 6, 4, 2, 3, 5, 7, 0, 1]]],
        hidden=[[[0]], [[1]], [[1, 2]]] + [(lambda n, m: [[x for x in R.sample(range(n + 1), n + 1) if x != m]])(n, R.randint(0, n)) for n in (100, 10 ** 4)],
    ),
    dict(
        id="sum-of-two-integers", title="Sum of Two Integers", difficulty="Medium", topic="Bit Manipulation",
        description="Return `a + b` without using the `+` or `-` operators.",
        constraints=["-1000 <= a, b <= 1000"],
        hints=["a ^ b adds without carrying; (a & b) << 1 is the carry. Repeat until there's no carry.",
               "In Python, mask to 32 bits so negative numbers terminate."],
        function={"name": "getSum", "params": [{"name": "a", "type": "int"}, {"name": "b", "type": "int"}], "returns": "int"},
        ref=get_sum,
        examples=[[1, 2], [2, 3]],
        hidden=[[0, 0], [-1, 1], [-12, -8], [1000, -1000], [-1000, -1000], [999, 1000], [-5, 3]],
    ),
]



# NeetCode roadmap order: districts appear in this order and problems inside follow it
ROADMAP = ["Arrays & Hashing", "Two Pointers", "Sliding Window", "Stack", "Binary Search", "Linked List", "Trees", "Tries",
           "Backtracking", "Graphs", "1-D Dynamic Programming", "2-D Dynamic Programming", "Greedy", "Intervals",
           "Math & Geometry", "Bit Manipulation"]
RETOPIC = {"climbing-stairs": "1-D Dynamic Programming", "coin-change": "1-D Dynamic Programming",
           "rotate-image": "Math & Geometry", "merge-k-sorted-lists": "Linked List"}

NC_ORDER = """contains-duplicate valid-anagram two-sum group-anagrams top-k-frequent-elements encode-and-decode-strings
product-of-array-except-self longest-consecutive-sequence valid-palindrome 3sum container-with-most-water
best-time-to-buy-and-sell-stock longest-substring-without-repeating-characters longest-repeating-character-replacement
valid-parentheses find-minimum-in-rotated-sorted-array search-in-rotated-sorted-array median-of-two-sorted-arrays
reverse-linked-list merge-two-sorted-lists linked-list-cycle reorder-list remove-nth-node-from-end-of-list merge-k-sorted-lists
invert-binary-tree maximum-depth-of-binary-tree same-tree subtree-of-another-tree lowest-common-ancestor-of-a-binary-search-tree
binary-tree-level-order-traversal validate-binary-search-tree kth-smallest-element-in-a-bst
construct-binary-tree-from-preorder-and-inorder-traversal implement-trie-prefix-tree design-add-and-search-words-data-structure
combination-sum word-search number-of-islands clone-graph pacific-atlantic-water-flow course-schedule
number-of-connected-components-in-an-undirected-graph graph-valid-tree climbing-stairs house-robber house-robber-ii
longest-palindromic-substring palindromic-substrings decode-ways coin-change maximum-product-subarray word-break
longest-increasing-subsequence unique-paths longest-common-subsequence maximum-subarray jump-game insert-interval
merge-intervals non-overlapping-intervals meeting-rooms meeting-rooms-ii rotate-image spiral-matrix set-matrix-zeroes
number-of-1-bits counting-bits reverse-bits missing-number sum-of-two-integers""".split()
# Hards stay playable for anyone who already cracked them, but don't show up otherwise
HIDE_UNLESS_SOLVED = {"median-of-two-sorted-arrays", "merge-k-sorted-lists"}
# LeetCode Premium-only problems (free on NeetCode); LeetCode sync skips these without Premium
PREMIUM = {"encode-and-decode-strings", "number-of-connected-components-in-an-undirected-graph", "graph-valid-tree",
           "meeting-rooms", "meeting-rooms-ii"}

def main():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".json"):
            os.remove(os.path.join(OUT, f))
    allp = PROBLEMS + NEW
    ids = [p["id"] for p in allp]
    assert sorted(ids) == sorted(NC_ORDER), set(ids) ^ set(NC_ORDER)
    for p in allp:
        p["topic"] = RETOPIC.get(p["id"], p["topic"])
        assert p["topic"] in ROADMAP, p["topic"]
        p["leetcode"] = p["id"]
        if p["id"] in HIDE_UNLESS_SOLVED:
            p["hideUnlessSolved"] = True
        if p["id"] in PREMIUM:
            p["premium"] = True
    for p in allp:
        order = NC_ORDER.index(p["id"])
        ref = p.pop("ref")
        examples, hidden = p.pop("examples"), p.pop("hidden")
        tests = [{"args": args, "expected": ref(*copy.deepcopy(args))} for args in examples + hidden]
        fn = FnSpec(p["function"])
        for t in tests:
            fn.check_args(t["args"])
        p["examples"] = len(examples)
        p["order"] = order
        p["tests"] = tests
        head = json.dumps({k: v for k, v in p.items() if k != "tests"}, indent=1)
        body = ",\n".join("  " + json.dumps(t, separators=(",", ":")) for t in tests)
        with open(os.path.join(OUT, p["id"] + ".json"), "w") as f:
            f.write(head[:-2] + ',\n "tests": [\n' + body + "\n ]\n}\n")
    print("wrote %d problems" % len(allp))


if __name__ == "__main__":
    main()
