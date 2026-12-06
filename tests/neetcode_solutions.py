"""Reference solutions for the NeetCode 75 problems, written the way a player would (LeetCode signatures).

Python covers every problem; the problems that exercise special harness features (design classes,
round trips, cycles, node lookups, graph nodes, in-place lists, string lists) have all languages.
"""

PY = {
    "contains-duplicate": """class Solution:
    def containsDuplicate(self, nums: List[int]) -> bool:
        return len(set(nums)) != len(nums)
""",
    "valid-anagram": """class Solution:
    def isAnagram(self, s: str, t: str) -> bool:
        return Counter(s) == Counter(t)
""",
    "top-k-frequent-elements": """class Solution:
    def topKFrequent(self, nums: List[int], k: int) -> List[int]:
        buckets = [[] for _ in range(len(nums) + 1)]
        for x, c in Counter(nums).items():
            buckets[c].append(x)
        out = []
        for b in reversed(buckets):
            out += b
            if len(out) >= k:
                return out[:k]
""",
    "encode-and-decode-strings": """class Codec:
    def encode(self, strs: List[str]) -> str:
        return "".join("%d#%s" % (len(s), s) for s in strs)

    def decode(self, s: str) -> List[str]:
        out, i = [], 0
        while i < len(s):
            j = s.index("#", i)
            n = int(s[i:j])
            out.append(s[j + 1:j + 1 + n])
            i = j + 1 + n
        return out
""",
    "longest-consecutive-sequence": """class Solution:
    def longestConsecutive(self, nums: List[int]) -> int:
        st, best = set(nums), 0
        for x in st:
            if x - 1 not in st:
                y = x
                while y + 1 in st:
                    y += 1
                best = max(best, y - x + 1)
        return best
""",
    "valid-palindrome": """class Solution:
    def isPalindrome(self, s: str) -> bool:
        lo, hi = 0, len(s) - 1
        while lo < hi:
            if not s[lo].isalnum():
                lo += 1
            elif not s[hi].isalnum():
                hi -= 1
            elif s[lo].lower() != s[hi].lower():
                return False
            else:
                lo += 1; hi -= 1
        return True
""",
    "3sum": """class Solution:
    def threeSum(self, nums: List[int]) -> List[List[int]]:
        nums.sort()
        out = []
        for i in range(len(nums)):
            if i and nums[i] == nums[i - 1]:
                continue
            lo, hi = i + 1, len(nums) - 1
            while lo < hi:
                s = nums[i] + nums[lo] + nums[hi]
                if s < 0:
                    lo += 1
                elif s > 0:
                    hi -= 1
                else:
                    out.append([nums[i], nums[lo], nums[hi]])
                    lo += 1
                    while lo < hi and nums[lo] == nums[lo - 1]:
                        lo += 1
        return out
""",
    "container-with-most-water": """class Solution:
    def maxArea(self, height: List[int]) -> int:
        lo, hi, best = 0, len(height) - 1, 0
        while lo < hi:
            best = max(best, (hi - lo) * min(height[lo], height[hi]))
            if height[lo] < height[hi]:
                lo += 1
            else:
                hi -= 1
        return best
""",
    "best-time-to-buy-and-sell-stock": """class Solution:
    def maxProfit(self, prices: List[int]) -> int:
        lo, best = prices[0], 0
        for p in prices:
            lo = min(lo, p)
            best = max(best, p - lo)
        return best
""",
    "longest-repeating-character-replacement": """class Solution:
    def characterReplacement(self, s: str, k: int) -> int:
        cnt, lo, top = {}, 0, 0
        for i, c in enumerate(s):
            cnt[c] = cnt.get(c, 0) + 1
            top = max(top, cnt[c])
            if i - lo + 1 - top > k:
                cnt[s[lo]] -= 1
                lo += 1
        return len(s) - lo
""",
    "find-minimum-in-rotated-sorted-array": """class Solution:
    def findMin(self, nums: List[int]) -> int:
        lo, hi = 0, len(nums) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if nums[mid] > nums[hi]:
                lo = mid + 1
            else:
                hi = mid
        return nums[lo]
""",
    "search-in-rotated-sorted-array": """class Solution:
    def search(self, nums: List[int], target: int) -> int:
        lo, hi = 0, len(nums) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if nums[mid] == target:
                return mid
            if nums[lo] <= nums[mid]:
                if nums[lo] <= target < nums[mid]:
                    hi = mid - 1
                else:
                    lo = mid + 1
            else:
                if nums[mid] < target <= nums[hi]:
                    lo = mid + 1
                else:
                    hi = mid - 1
        return -1
""",
    "merge-two-sorted-lists": """class Solution:
    def mergeTwoLists(self, list1: Optional[ListNode], list2: Optional[ListNode]) -> Optional[ListNode]:
        dummy = tail = ListNode()
        while list1 and list2:
            if list1.val <= list2.val:
                tail.next, list1 = list1, list1.next
            else:
                tail.next, list2 = list2, list2.next
            tail = tail.next
        tail.next = list1 or list2
        return dummy.next
""",
    "linked-list-cycle": """class Solution:
    def hasCycle(self, head: Optional[ListNode]) -> bool:
        slow = fast = head
        while fast and fast.next:
            slow, fast = slow.next, fast.next.next
            if slow is fast:
                return True
        return False
""",
    "reorder-list": """class Solution:
    def reorderList(self, head: Optional[ListNode]) -> None:
        slow = fast = head
        while fast.next and fast.next.next:
            slow, fast = slow.next, fast.next.next
        prev, cur = None, slow.next
        slow.next = None
        while cur:
            cur.next, prev, cur = prev, cur, cur.next
        a, b = head, prev
        while b:
            an, bn = a.next, b.next
            a.next, b.next = b, an
            a, b = an, bn
""",
    "remove-nth-node-from-end-of-list": """class Solution:
    def removeNthFromEnd(self, head: Optional[ListNode], n: int) -> Optional[ListNode]:
        dummy = ListNode(0, head)
        lead = trail = dummy
        for _ in range(n):
            lead = lead.next
        while lead.next:
            lead, trail = lead.next, trail.next
        trail.next = trail.next.next
        return dummy.next
""",
    "same-tree": """class Solution:
    def isSameTree(self, p: Optional[TreeNode], q: Optional[TreeNode]) -> bool:
        if not p or not q:
            return p is q
        return p.val == q.val and self.isSameTree(p.left, q.left) and self.isSameTree(p.right, q.right)
""",
    "subtree-of-another-tree": """class Solution:
    def isSubtree(self, root: Optional[TreeNode], subRoot: Optional[TreeNode]) -> bool:
        def same(a, b):
            if not a or not b:
                return a is b
            return a.val == b.val and same(a.left, b.left) and same(a.right, b.right)
        if not root:
            return False
        return same(root, subRoot) or self.isSubtree(root.left, subRoot) or self.isSubtree(root.right, subRoot)
""",
    "lowest-common-ancestor-of-a-binary-search-tree": """class Solution:
    def lowestCommonAncestor(self, root: 'TreeNode', p: 'TreeNode', q: 'TreeNode') -> 'TreeNode':
        while root:
            if p.val < root.val and q.val < root.val:
                root = root.left
            elif p.val > root.val and q.val > root.val:
                root = root.right
            else:
                return root
""",
    "binary-tree-level-order-traversal": """class Solution:
    def levelOrder(self, root: Optional[TreeNode]) -> List[List[int]]:
        out, q = [], deque([root] if root else [])
        while q:
            out.append([])
            for _ in range(len(q)):
                n = q.popleft()
                out[-1].append(n.val)
                if n.left: q.append(n.left)
                if n.right: q.append(n.right)
        return out
""",
    "validate-binary-search-tree": """class Solution:
    def isValidBST(self, root: Optional[TreeNode]) -> bool:
        st, prev, n = [], None, root
        while st or n:
            while n:
                st.append(n); n = n.left
            n = st.pop()
            if prev is not None and n.val <= prev:
                return False
            prev, n = n.val, n.right
        return True
""",
    "kth-smallest-element-in-a-bst": """class Solution:
    def kthSmallest(self, root: Optional[TreeNode], k: int) -> int:
        st, n = [], root
        while True:
            while n:
                st.append(n); n = n.left
            n = st.pop()
            k -= 1
            if k == 0:
                return n.val
            n = n.right
""",
    "construct-binary-tree-from-preorder-and-inorder-traversal": """class Solution:
    def buildTree(self, preorder: List[int], inorder: List[int]) -> Optional[TreeNode]:
        pos = {v: i for i, v in enumerate(inorder)}
        it = iter(preorder)
        def go(lo, hi):
            if lo > hi:
                return None
            v = next(it)
            n = TreeNode(v)
            n.left = go(lo, pos[v] - 1)
            n.right = go(pos[v] + 1, hi)
            return n
        return go(0, len(inorder) - 1)
""",
    "implement-trie-prefix-tree": """class Trie:

    def __init__(self):
        self.root = {}

    def insert(self, word: str) -> None:
        n = self.root
        for c in word:
            n = n.setdefault(c, {})
        n["$"] = True

    def search(self, word: str) -> bool:
        n = self._walk(word)
        return n is not None and "$" in n

    def startsWith(self, prefix: str) -> bool:
        return self._walk(prefix) is not None

    def _walk(self, s):
        n = self.root
        for c in s:
            if c not in n:
                return None
            n = n[c]
        return n
""",
    "design-add-and-search-words-data-structure": """class WordDictionary:

    def __init__(self):
        self.root = {}

    def addWord(self, word: str) -> None:
        n = self.root
        for c in word:
            n = n.setdefault(c, {})
        n["$"] = True

    def search(self, word: str) -> bool:
        def go(n, i):
            if i == len(word):
                return "$" in n
            if word[i] == ".":
                return any(go(ch, i + 1) for k, ch in n.items() if k != "$")
            return word[i] in n and go(n[word[i]], i + 1)
        return go(self.root, 0)
""",
    "combination-sum": """class Solution:
    def combinationSum(self, candidates: List[int], target: int) -> List[List[int]]:
        out = []
        def go(i, left, cur):
            if left == 0:
                out.append(cur[:]); return
            if i == len(candidates) or left < 0:
                return
            cur.append(candidates[i]); go(i, left - candidates[i], cur); cur.pop()
            go(i + 1, left, cur)
        go(0, target, [])
        return out
""",
    "word-search": """class Solution:
    def exist(self, board: List[List[str]], word: str) -> bool:
        h, w = len(board), len(board[0])
        def dfs(r, c, i):
            if i == len(word):
                return True
            if r < 0 or c < 0 or r >= h or c >= w or board[r][c] != word[i]:
                return False
            board[r][c] = "#"
            ok = dfs(r + 1, c, i + 1) or dfs(r - 1, c, i + 1) or dfs(r, c + 1, i + 1) or dfs(r, c - 1, i + 1)
            board[r][c] = word[i]
            return ok
        return any(dfs(r, c, 0) for r in range(h) for c in range(w))
""",
    "clone-graph": """class Solution:
    def cloneGraph(self, node: Optional['Node']) -> Optional['Node']:
        if not node:
            return None
        copies = {node: Node(node.val)}
        st = [node]
        while st:
            n = st.pop()
            for m in n.neighbors:
                if m not in copies:
                    copies[m] = Node(m.val)
                    st.append(m)
                copies[n].neighbors.append(copies[m])
        return copies[node]
""",
    "pacific-atlantic-water-flow": """class Solution:
    def pacificAtlantic(self, heights: List[List[int]]) -> List[List[int]]:
        h, w = len(heights), len(heights[0])
        def flow(starts):
            seen, st = set(starts), list(starts)
            while st:
                r, c = st.pop()
                for y, x in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                    if 0 <= y < h and 0 <= x < w and (y, x) not in seen and heights[y][x] >= heights[r][c]:
                        seen.add((y, x)); st.append((y, x))
            return seen
        p = flow([(0, c) for c in range(w)] + [(r, 0) for r in range(h)])
        a = flow([(h - 1, c) for c in range(w)] + [(r, w - 1) for r in range(h)])
        return [list(x) for x in p & a]
""",
    "course-schedule": """class Solution:
    def canFinish(self, numCourses: int, prerequisites: List[List[int]]) -> bool:
        g = [[] for _ in range(numCourses)]
        indeg = [0] * numCourses
        for a, b in prerequisites:
            g[b].append(a); indeg[a] += 1
        q = [i for i in range(numCourses) if indeg[i] == 0]
        for x in q:
            for y in g[x]:
                indeg[y] -= 1
                if indeg[y] == 0:
                    q.append(y)
        return len(q) == numCourses
""",
    "number-of-connected-components-in-an-undirected-graph": """class Solution:
    def countComponents(self, n: int, edges: List[List[int]]) -> int:
        par = list(range(n))
        def find(x):
            while par[x] != x:
                par[x] = par[par[x]]; x = par[x]
            return x
        for a, b in edges:
            ra, rb = find(a), find(b)
            if ra != rb:
                par[ra] = rb; n -= 1
        return n
""",
    "graph-valid-tree": """class Solution:
    def validTree(self, n: int, edges: List[List[int]]) -> bool:
        if len(edges) != n - 1:
            return False
        g = defaultdict(list)
        for a, b in edges:
            g[a].append(b); g[b].append(a)
        seen, st = {0}, [0]
        while st:
            for y in g[st.pop()]:
                if y not in seen:
                    seen.add(y); st.append(y)
        return len(seen) == n
""",
    "house-robber": """class Solution:
    def rob(self, nums: List[int]) -> int:
        a = b = 0
        for x in nums:
            a, b = b, max(b, a + x)
        return b
""",
    "house-robber-ii": """class Solution:
    def rob(self, nums: List[int]) -> int:
        def line(xs):
            a = b = 0
            for x in xs:
                a, b = b, max(b, a + x)
            return b
        return nums[0] if len(nums) == 1 else max(line(nums[1:]), line(nums[:-1]))
""",
    "longest-palindromic-substring": """class Solution:
    def longestPalindrome(self, s: str) -> str:
        best = s[0]
        for c in range(len(s)):
            for lo, hi in ((c - 1, c + 1), (c, c + 1)):
                while lo >= 0 and hi < len(s) and s[lo] == s[hi]:
                    lo -= 1; hi += 1
                if hi - lo - 1 >= len(best):   # prefer later ties: still accepted
                    best = s[lo + 1:hi]
        return best
""",
    "palindromic-substrings": """class Solution:
    def countSubstrings(self, s: str) -> int:
        n = 0
        for c in range(2 * len(s) - 1):
            lo, hi = c // 2, (c + 1) // 2
            while lo >= 0 and hi < len(s) and s[lo] == s[hi]:
                n += 1; lo -= 1; hi += 1
        return n
""",
    "decode-ways": """class Solution:
    def numDecodings(self, s: str) -> int:
        dp = [1] + [0] * len(s)
        for i in range(1, len(s) + 1):
            if s[i - 1] != "0":
                dp[i] += dp[i - 1]
            if i > 1 and "10" <= s[i - 2:i] <= "26":
                dp[i] += dp[i - 2]
        return dp[-1]
""",
    "maximum-product-subarray": """class Solution:
    def maxProduct(self, nums: List[int]) -> int:
        best = hi = lo = nums[0]
        for x in nums[1:]:
            cand = (x, hi * x, lo * x)
            hi, lo = max(cand), min(cand)
            best = max(best, hi)
        return best
""",
    "word-break": """class Solution:
    def wordBreak(self, s: str, wordDict: List[str]) -> bool:
        ok = [True] + [False] * len(s)
        for i in range(1, len(s) + 1):
            for w in wordDict:
                if len(w) <= i and ok[i - len(w)] and s[i - len(w):i] == w:
                    ok[i] = True
                    break
        return ok[-1]
""",
    "longest-increasing-subsequence": """class Solution:
    def lengthOfLIS(self, nums: List[int]) -> int:
        tails = []
        for x in nums:
            i = bisect.bisect_left(tails, x)
            tails[i:i + 1] = [x]
        return len(tails)
""",
    "unique-paths": """class Solution:
    def uniquePaths(self, m: int, n: int) -> int:
        row = [1] * n
        for _ in range(m - 1):
            for j in range(1, n):
                row[j] += row[j - 1]
        return row[-1]
""",
    "longest-common-subsequence": """class Solution:
    def longestCommonSubsequence(self, text1: str, text2: str) -> int:
        prev = [0] * (len(text2) + 1)
        for a in text1:
            cur = [0]
            for j, b in enumerate(text2):
                cur.append(prev[j] + 1 if a == b else max(prev[j + 1], cur[j]))
            prev = cur
        return prev[-1]
""",
    "maximum-subarray": """class Solution:
    def maxSubArray(self, nums: List[int]) -> int:
        best = cur = nums[0]
        for x in nums[1:]:
            cur = max(x, cur + x)
            best = max(best, cur)
        return best
""",
    "jump-game": """class Solution:
    def canJump(self, nums: List[int]) -> bool:
        goal = len(nums) - 1
        for i in range(len(nums) - 2, -1, -1):
            if i + nums[i] >= goal:
                goal = i
        return goal == 0
""",
    "insert-interval": """class Solution:
    def insert(self, intervals: List[List[int]], newInterval: List[int]) -> List[List[int]]:
        out, s, e = [], newInterval[0], newInterval[1]
        i = 0
        while i < len(intervals) and intervals[i][1] < s:
            out.append(intervals[i]); i += 1
        while i < len(intervals) and intervals[i][0] <= e:
            s, e = min(s, intervals[i][0]), max(e, intervals[i][1]); i += 1
        return out + [[s, e]] + intervals[i:]
""",
    "non-overlapping-intervals": """class Solution:
    def eraseOverlapIntervals(self, intervals: List[List[int]]) -> int:
        intervals.sort(key=lambda x: x[1])
        end, removed = -inf, 0
        for s, e in intervals:
            if s >= end:
                end = e
            else:
                removed += 1
        return removed
""",
    "meeting-rooms": """class Solution:
    def canAttendMeetings(self, intervals: List[List[int]]) -> bool:
        intervals.sort()
        return all(intervals[i][0] >= intervals[i - 1][1] for i in range(1, len(intervals)))
""",
    "meeting-rooms-ii": """class Solution:
    def minMeetingRooms(self, intervals: List[List[int]]) -> int:
        ends = []
        for s, e in sorted(intervals):
            if ends and ends[0] <= s:
                heappop(ends)
            heappush(ends, e)
        return len(ends)
""",
    "spiral-matrix": """class Solution:
    def spiralOrder(self, matrix: List[List[int]]) -> List[int]:
        out = []
        top, bot, left, right = 0, len(matrix) - 1, 0, len(matrix[0]) - 1
        while top <= bot and left <= right:
            out += matrix[top][left:right + 1]; top += 1
            out += [matrix[r][right] for r in range(top, bot + 1)]; right -= 1
            if top <= bot:
                out += matrix[bot][left:right + 1][::-1]; bot -= 1
            if left <= right:
                out += [matrix[r][left] for r in range(bot, top - 1, -1)]; left += 1
        return out
""",
    "set-matrix-zeroes": """class Solution:
    def setZeroes(self, matrix: List[List[int]]) -> None:
        rows = {r for r, row in enumerate(matrix) if 0 in row}
        cols = {c for row in matrix for c, x in enumerate(row) if x == 0}
        for r, row in enumerate(matrix):
            for c in range(len(row)):
                if r in rows or c in cols:
                    row[c] = 0
""",
    "number-of-1-bits": """class Solution:
    def hammingWeight(self, n: int) -> int:
        c = 0
        while n:
            n &= n - 1; c += 1
        return c
""",
    "counting-bits": """class Solution:
    def countBits(self, n: int) -> List[int]:
        ans = [0] * (n + 1)
        for i in range(1, n + 1):
            ans[i] = ans[i >> 1] + (i & 1)
        return ans
""",
    "reverse-bits": """class Solution:
    def reverseBits(self, n: int) -> int:
        r = 0
        for _ in range(32):
            r = (r << 1) | (n & 1); n >>= 1
        return r
""",
    "missing-number": """class Solution:
    def missingNumber(self, nums: List[int]) -> int:
        x = len(nums)
        for i, v in enumerate(nums):
            x ^= i ^ v
        return x
""",
    "sum-of-two-integers": """class Solution:
    def getSum(self, a: int, b: int) -> int:
        M = 0xFFFFFFFF
        while b & M:
            a, b = a ^ b, (a & b) << 1
        a &= M
        return a if a <= 0x7FFFFFFF else ~(a ^ M)
""",
}

# ------------------------------------------------------------------ every language, feature problems
MULTI = {
    "implement-trie-prefix-tree": {
        "javascript": """var Trie = function() { this.root = {}; };
Trie.prototype.insert = function(word) { let n = this.root; for (const c of word) n = n[c] ??= {}; n.$ = true; };
Trie.prototype.walk = function(s) { let n = this.root; for (const c of s) { n = n[c]; if (!n) return null; } return n; };
Trie.prototype.search = function(word) { const n = this.walk(word); return !!(n && n.$); };
Trie.prototype.startsWith = function(prefix) { return this.walk(prefix) !== null; };
""",
        "java": """class Trie {
    private final Trie[] kids = new Trie[26];
    private boolean end;
    public Trie() {}
    public void insert(String word) {
        Trie n = this;
        for (char c : word.toCharArray()) { if (n.kids[c - 'a'] == null) n.kids[c - 'a'] = new Trie(); n = n.kids[c - 'a']; }
        n.end = true;
    }
    private Trie walk(String s) { Trie n = this; for (char c : s.toCharArray()) { n = n.kids[c - 'a']; if (n == null) return null; } return n; }
    public boolean search(String word) { Trie n = walk(word); return n != null && n.end; }
    public boolean startsWith(String prefix) { return walk(prefix) != null; }
}
""",
        "kotlin": """class Trie() {
    private class N { val kids = HashMap<Char, N>(); var end = false }
    private val root = N()
    fun insert(word: String) { var n = root; for (c in word) n = n.kids.getOrPut(c) { N() }; n.end = true }
    private fun walk(s: String): N? { var n = root; for (c in s) n = n.kids[c] ?: return null; return n }
    fun search(word: String): Boolean = walk(word)?.end == true
    fun startsWith(prefix: String): Boolean = walk(prefix) != null
}
""",
        "cpp": """class Trie {
    struct N { N* kids[26] = {}; bool end = false; };
    N* root = new N();
    N* walk(const string& s) { N* n = root; for (char c : s) { n = n->kids[c - 'a']; if (!n) return nullptr; } return n; }
public:
    Trie() {}
    void insert(string word) { N* n = root; for (char c : word) { if (!n->kids[c - 'a']) n->kids[c - 'a'] = new N(); n = n->kids[c - 'a']; } n->end = true; }
    bool search(string word) { N* n = walk(word); return n && n->end; }
    bool startsWith(string prefix) { return walk(prefix) != nullptr; }
};
""",
        "go": """type Trie struct {
	kids map[byte]*Trie
	end  bool
}

func Constructor() Trie { return Trie{kids: map[byte]*Trie{}} }

func (this *Trie) Insert(word string) {
	n := this
	for i := 0; i < len(word); i++ {
		if n.kids[word[i]] == nil {
			t := Constructor()
			n.kids[word[i]] = &t
		}
		n = n.kids[word[i]]
	}
	n.end = true
}

func (this *Trie) walk(s string) *Trie {
	n := this
	for i := 0; i < len(s) && n != nil; i++ {
		n = n.kids[s[i]]
	}
	return n
}

func (this *Trie) Search(word string) bool { n := this.walk(word); return n != nil && n.end }

func (this *Trie) StartsWith(prefix string) bool { return this.walk(prefix) != nil }
""",
        "rust": """use std::collections::HashMap;
#[derive(Default)]
struct Trie { kids: HashMap<char, Trie>, end: bool }

impl Trie {
    fn new() -> Self { Default::default() }
    fn insert(&mut self, word: String) {
        let mut n = self;
        for c in word.chars() { n = n.kids.entry(c).or_default(); }
        n.end = true;
    }
    fn walk(&self, s: &str) -> Option<&Trie> {
        let mut n = self;
        for c in s.chars() { n = n.kids.get(&c)?; }
        Some(n)
    }
    fn search(&self, word: String) -> bool { self.walk(&word).map_or(false, |n| n.end) }
    fn starts_with(&self, prefix: String) -> bool { self.walk(&prefix).is_some() }
}
""",
    },
    "encode-and-decode-strings": {
        "javascript": """var encode = function(strs) { return strs.map((s) => s.length + '#' + s).join(''); };
var decode = function(s) {
    const out = []; let i = 0;
    while (i < s.length) { const j = s.indexOf('#', i); const n = +s.slice(i, j); out.push(s.slice(j + 1, j + 1 + n)); i = j + 1 + n; }
    return out;
};
""",
        "java": """public class Codec {
    public String encode(List<String> strs) {
        StringBuilder b = new StringBuilder();
        for (String s : strs) b.append(s.length()).append('#').append(s);
        return b.toString();
    }
    public List<String> decode(String s) {
        List<String> out = new ArrayList<>();
        int i = 0;
        while (i < s.length()) { int j = s.indexOf('#', i); int n = Integer.parseInt(s.substring(i, j)); out.add(s.substring(j + 1, j + 1 + n)); i = j + 1 + n; }
        return out;
    }
}
""",
        "kotlin": """class Codec {
    fun encode(strs: List<String>): String = strs.joinToString("") { "${it.length}#$it" }
    fun decode(s: String): List<String> {
        val out = ArrayList<String>(); var i = 0
        while (i < s.length) { val j = s.indexOf('#', i); val n = s.substring(i, j).toInt(); out.add(s.substring(j + 1, j + 1 + n)); i = j + 1 + n }
        return out
    }
}
""",
        "cpp": """class Codec {
public:
    string encode(vector<string>& strs) {
        string o;
        for (auto& s : strs) o += to_string(s.size()) + "#" + s;
        return o;
    }
    vector<string> decode(string s) {
        vector<string> out; size_t i = 0;
        while (i < s.size()) { size_t j = s.find('#', i); int n = stoi(s.substr(i, j - i)); out.push_back(s.substr(j + 1, n)); i = j + 1 + n; }
        return out;
    }
};
""",
        "go": """type Codec struct {
}

func (codec *Codec) Encode(strs []string) string {
	var b strings.Builder
	for _, s := range strs {
		b.WriteString(strconv.Itoa(len(s)) + "#" + s)
	}
	return b.String()
}

func (codec *Codec) Decode(s string) []string {
	out := []string{}
	for i := 0; i < len(s); {
		j := i + strings.IndexByte(s[i:], '#')
		n, _ := strconv.Atoi(s[i:j])
		out = append(out, s[j+1:j+1+n])
		i = j + 1 + n
	}
	return out
}
""",
        "rust": """struct Codec {}

impl Codec {
    fn new() -> Self { Codec {} }
    fn encode(&self, strs: Vec<String>) -> String { strs.iter().map(|s| format!("{}#{}", s.len(), s)).collect() }
    fn decode(&self, s: String) -> Vec<String> {
        let b = s.as_bytes(); let mut out = Vec::new(); let mut i = 0;
        while i < b.len() {
            let mut j = i; while b[j] != b'#' { j += 1; }
            let n: usize = s[i..j].parse().unwrap();
            out.push(s[j + 1..j + 1 + n].to_string()); i = j + 1 + n;
        }
        out
    }
}
""",
    },
    "linked-list-cycle": {
        "javascript": """var hasCycle = function(head) {
    let s = head, f = head;
    while (f && f.next) { s = s.next; f = f.next.next; if (s === f) return true; }
    return false;
};
""",
        "java": """public class Solution {
    public boolean hasCycle(ListNode head) {
        ListNode s = head, f = head;
        while (f != null && f.next != null) { s = s.next; f = f.next.next; if (s == f) return true; }
        return false;
    }
}
""",
        "kotlin": """class Solution {
    fun hasCycle(head: ListNode?): Boolean {
        var s = head; var f = head
        while (f?.next != null) { s = s?.next; f = f.next?.next; if (s === f) return true }
        return false
    }
}
""",
        "cpp": """class Solution {
public:
    bool hasCycle(ListNode *head) {
        ListNode *s = head, *f = head;
        while (f && f->next) { s = s->next; f = f->next->next; if (s == f) return true; }
        return false;
    }
};
""",
        "go": """func hasCycle(head *ListNode) bool {
	s, f := head, head
	for f != nil && f.Next != nil {
		s, f = s.Next, f.Next.Next
		if s == f {
			return true
		}
	}
	return false
}
""",
    },
    "lowest-common-ancestor-of-a-binary-search-tree": {
        "javascript": """var lowestCommonAncestor = function(root, p, q) {
    while (root) {
        if (p.val < root.val && q.val < root.val) root = root.left;
        else if (p.val > root.val && q.val > root.val) root = root.right;
        else return root;
    }
    return null;
};
""",
        "java": """class Solution {
    public TreeNode lowestCommonAncestor(TreeNode root, TreeNode p, TreeNode q) {
        while (root != null) {
            if (p.val < root.val && q.val < root.val) root = root.left;
            else if (p.val > root.val && q.val > root.val) root = root.right;
            else return root;
        }
        return null;
    }
}
""",
        "kotlin": """class Solution {
    fun lowestCommonAncestor(root: TreeNode?, p: TreeNode?, q: TreeNode?): TreeNode? {
        var n = root
        while (n != null) {
            if (p!!.`val` < n.`val` && q!!.`val` < n.`val`) n = n.left
            else if (p.`val` > n.`val` && q!!.`val` > n.`val`) n = n.right
            else return n
        }
        return null
    }
}
""",
        "cpp": """class Solution {
public:
    TreeNode* lowestCommonAncestor(TreeNode* root, TreeNode* p, TreeNode* q) {
        while (root) {
            if (p->val < root->val && q->val < root->val) root = root->left;
            else if (p->val > root->val && q->val > root->val) root = root->right;
            else return root;
        }
        return nullptr;
    }
};
""",
        "go": """func lowestCommonAncestor(root, p, q *TreeNode) *TreeNode {
	for root != nil {
		if p.Val < root.Val && q.Val < root.Val {
			root = root.Left
		} else if p.Val > root.Val && q.Val > root.Val {
			root = root.Right
		} else {
			return root
		}
	}
	return nil
}
""",
        "rust": """use std::rc::Rc;
use std::cell::RefCell;
impl Solution {
    pub fn lowest_common_ancestor(root: Option<Rc<RefCell<TreeNode>>>, p: Option<Rc<RefCell<TreeNode>>>, q: Option<Rc<RefCell<TreeNode>>>) -> Option<Rc<RefCell<TreeNode>>> {
        let (pv, qv) = (p.unwrap().borrow().val, q.unwrap().borrow().val);
        let mut cur = root;
        while let Some(n) = cur.clone() {
            let v = n.borrow().val;
            if pv < v && qv < v { cur = n.borrow().left.clone(); }
            else if pv > v && qv > v { cur = n.borrow().right.clone(); }
            else { return Some(n); }
        }
        None
    }
}
""",
    },
    "clone-graph": {
        "javascript": """var cloneGraph = function(node) {
    if (!node) return null;
    const m = new Map();
    const go = (n) => {
        if (m.has(n)) return m.get(n);
        const c = new _Node(n.val); m.set(n, c);
        c.neighbors = n.neighbors.map(go);
        return c;
    };
    return go(node);
};
""",
        "java": """class Solution {
    private final Map<Node, Node> m = new HashMap<>();
    public Node cloneGraph(Node node) {
        if (node == null) return null;
        if (m.containsKey(node)) return m.get(node);
        Node c = new Node(node.val);
        m.put(node, c);
        for (Node x : node.neighbors) c.neighbors.add(cloneGraph(x));
        return c;
    }
}
""",
        "kotlin": """class Solution {
    private val m = HashMap<Node, Node>()
    fun cloneGraph(node: Node?): Node? {
        if (node == null) return null
        m[node]?.let { return it }
        val c = Node(node.`val`)
        m[node] = c
        for (x in node.neighbors) c.neighbors.add(cloneGraph(x))
        return c
    }
}
""",
        "cpp": """class Solution {
    unordered_map<Node*, Node*> m;
public:
    Node* cloneGraph(Node* node) {
        if (!node) return nullptr;
        if (m.count(node)) return m[node];
        Node* c = new Node(node->val);
        m[node] = c;
        for (Node* x : node->neighbors) c->neighbors.push_back(cloneGraph(x));
        return c;
    }
};
""",
        "go": """func cloneGraph(node *Node) *Node {
	m := map[*Node]*Node{}
	var go_ func(n *Node) *Node
	go_ = func(n *Node) *Node {
		if n == nil {
			return nil
		}
		if c, ok := m[n]; ok {
			return c
		}
		c := &Node{Val: n.Val}
		m[n] = c
		for _, x := range n.Neighbors {
			c.Neighbors = append(c.Neighbors, go_(x))
		}
		return c
	}
	return go_(node)
}
""",
    },
    "reorder-list": {
        "javascript": """var reorderList = function(head) {
    const a = []; for (let n = head; n; n = n.next) a.push(n);
    let i = 0, j = a.length - 1, prev = null;
    while (i <= j) { if (prev) prev.next = a[i]; if (i !== j) { a[i].next = a[j]; prev = a[j]; } else prev = a[i]; i++; j--; }
    prev.next = null;
};
""",
        "java": """class Solution {
    public void reorderList(ListNode head) {
        ListNode s = head, f = head;
        while (f.next != null && f.next.next != null) { s = s.next; f = f.next.next; }
        ListNode prev = null, cur = s.next; s.next = null;
        while (cur != null) { ListNode nx = cur.next; cur.next = prev; prev = cur; cur = nx; }
        ListNode a = head, b = prev;
        while (b != null) { ListNode an = a.next, bn = b.next; a.next = b; b.next = an; a = an; b = bn; }
    }
}
""",
        "kotlin": """class Solution {
    fun reorderList(head: ListNode?): Unit {
        val a = ArrayList<ListNode>(); var n = head
        while (n != null) { a.add(n); n = n.next }
        var i = 0; var j = a.size - 1; var prev: ListNode? = null
        while (i <= j) { prev?.next = a[i]; if (i != j) { a[i].next = a[j]; prev = a[j] } else prev = a[i]; i++; j-- }
        prev?.next = null
    }
}
""",
        "cpp": """class Solution {
public:
    void reorderList(ListNode* head) {
        vector<ListNode*> a; for (ListNode* n = head; n; n = n->next) a.push_back(n);
        int i = 0, j = (int)a.size() - 1; ListNode* prev = nullptr;
        while (i <= j) { if (prev) prev->next = a[i]; if (i != j) { a[i]->next = a[j]; prev = a[j]; } else prev = a[i]; i++; j--; }
        prev->next = nullptr;
    }
};
""",
        "go": """func reorderList(head *ListNode) {
	a := []*ListNode{}
	for n := head; n != nil; n = n.Next {
		a = append(a, n)
	}
	var prev *ListNode
	for i, j := 0, len(a)-1; i <= j; i, j = i+1, j-1 {
		if prev != nil {
			prev.Next = a[i]
		}
		if i != j {
			a[i].Next = a[j]
			prev = a[j]
		} else {
			prev = a[i]
		}
	}
	prev.Next = nil
}
""",
        "rust": """impl Solution {
    pub fn reorder_list(head: &mut Option<Box<ListNode>>) {
        let mut vals = Vec::new();
        let mut cur = head.as_ref();
        while let Some(n) = cur { vals.push(n.val); cur = n.next.as_ref(); }
        let (mut i, mut j) = (0usize, vals.len());
        let mut order = Vec::new();
        while i < j { order.push(vals[i]); i += 1; if i < j { j -= 1; order.push(vals[j]); } }
        let mut cur = head.as_mut();
        for v in order { if let Some(n) = cur { n.val = v; cur = n.next.as_mut(); } }
    }
}
""",
    },
    "word-break": {
        "javascript": """var wordBreak = function(s, wordDict) {
    const ok = [true];
    for (let i = 1; i <= s.length; i++) ok[i] = wordDict.some((w) => w.length <= i && ok[i - w.length] && s.startsWith(w, i - w.length));
    return ok[s.length];
};
""",
        "java": """class Solution {
    public boolean wordBreak(String s, List<String> wordDict) {
        boolean[] ok = new boolean[s.length() + 1]; ok[0] = true;
        for (int i = 1; i <= s.length(); i++) for (String w : wordDict) if (w.length() <= i && ok[i - w.length()] && s.startsWith(w, i - w.length())) { ok[i] = true; break; }
        return ok[s.length()];
    }
}
""",
        "kotlin": """class Solution {
    fun wordBreak(s: String, wordDict: List<String>): Boolean {
        val ok = BooleanArray(s.length + 1); ok[0] = true
        for (i in 1..s.length) ok[i] = wordDict.any { it.length <= i && ok[i - it.length] && s.startsWith(it, i - it.length) }
        return ok[s.length]
    }
}
""",
        "cpp": """class Solution {
public:
    bool wordBreak(string s, vector<string>& wordDict) {
        vector<bool> ok(s.size() + 1); ok[0] = true;
        for (size_t i = 1; i <= s.size(); i++) for (auto& w : wordDict) if (w.size() <= i && ok[i - w.size()] && s.compare(i - w.size(), w.size(), w) == 0) { ok[i] = true; break; }
        return ok[s.size()];
    }
};
""",
        "go": """func wordBreak(s string, wordDict []string) bool {
	ok := make([]bool, len(s)+1)
	ok[0] = true
	for i := 1; i <= len(s); i++ {
		for _, w := range wordDict {
			if len(w) <= i && ok[i-len(w)] && s[i-len(w):i] == w {
				ok[i] = true
				break
			}
		}
	}
	return ok[len(s)]
}
""",
        "rust": """impl Solution {
    pub fn word_break(s: String, word_dict: Vec<String>) -> bool {
        let mut ok = vec![false; s.len() + 1]; ok[0] = true;
        for i in 1..=s.len() { ok[i] = word_dict.iter().any(|w| w.len() <= i && ok[i - w.len()] && &s[i - w.len()..i] == w); }
        ok[s.len()]
    }
}
""",
    },
    "spiral-matrix": {
        "javascript": """var spiralOrder = function(matrix) {
    const out = []; let t = 0, b = matrix.length - 1, l = 0, r = matrix[0].length - 1;
    while (t <= b && l <= r) {
        for (let c = l; c <= r; c++) out.push(matrix[t][c]); t++;
        for (let i = t; i <= b; i++) out.push(matrix[i][r]); r--;
        if (t <= b) { for (let c = r; c >= l; c--) out.push(matrix[b][c]); b--; }
        if (l <= r) { for (let i = b; i >= t; i--) out.push(matrix[i][l]); l++; }
    }
    return out;
};
""",
        "java": """class Solution {
    public List<Integer> spiralOrder(int[][] matrix) {
        List<Integer> out = new ArrayList<>(); int t = 0, b = matrix.length - 1, l = 0, r = matrix[0].length - 1;
        while (t <= b && l <= r) {
            for (int c = l; c <= r; c++) out.add(matrix[t][c]); t++;
            for (int i = t; i <= b; i++) out.add(matrix[i][r]); r--;
            if (t <= b) { for (int c = r; c >= l; c--) out.add(matrix[b][c]); b--; }
            if (l <= r) { for (int i = b; i >= t; i--) out.add(matrix[i][l]); l++; }
        }
        return out;
    }
}
""",
        "kotlin": """class Solution {
    fun spiralOrder(matrix: Array<IntArray>): List<Int> {
        val out = ArrayList<Int>(); var t = 0; var b = matrix.size - 1; var l = 0; var r = matrix[0].size - 1
        while (t <= b && l <= r) {
            for (c in l..r) out.add(matrix[t][c]); t++
            for (i in t..b) out.add(matrix[i][r]); r--
            if (t <= b) { for (c in r downTo l) out.add(matrix[b][c]); b-- }
            if (l <= r) { for (i in b downTo t) out.add(matrix[i][l]); l++ }
        }
        return out
    }
}
""",
        "cpp": """class Solution {
public:
    vector<int> spiralOrder(vector<vector<int>>& matrix) {
        vector<int> out; int t = 0, b = matrix.size() - 1, l = 0, r = matrix[0].size() - 1;
        while (t <= b && l <= r) {
            for (int c = l; c <= r; c++) out.push_back(matrix[t][c]); t++;
            for (int i = t; i <= b; i++) out.push_back(matrix[i][r]); r--;
            if (t <= b) { for (int c = r; c >= l; c--) out.push_back(matrix[b][c]); b--; }
            if (l <= r) { for (int i = b; i >= t; i--) out.push_back(matrix[i][l]); l++; }
        }
        return out;
    }
};
""",
        "go": """func spiralOrder(matrix [][]int) []int {
	out := []int{}
	t, b, l, r := 0, len(matrix)-1, 0, len(matrix[0])-1
	for t <= b && l <= r {
		for c := l; c <= r; c++ {
			out = append(out, matrix[t][c])
		}
		t++
		for i := t; i <= b; i++ {
			out = append(out, matrix[i][r])
		}
		r--
		if t <= b {
			for c := r; c >= l; c-- {
				out = append(out, matrix[b][c])
			}
			b--
		}
		if l <= r {
			for i := b; i >= t; i-- {
				out = append(out, matrix[i][l])
			}
			l++
		}
	}
	return out
}
""",
        "rust": """impl Solution {
    pub fn spiral_order(matrix: Vec<Vec<i32>>) -> Vec<i32> {
        let mut out = Vec::new();
        let (mut t, mut b, mut l, mut r) = (0i32, matrix.len() as i32 - 1, 0i32, matrix[0].len() as i32 - 1);
        while t <= b && l <= r {
            for c in l..=r { out.push(matrix[t as usize][c as usize]); } t += 1;
            for i in t..=b { out.push(matrix[i as usize][r as usize]); } r -= 1;
            if t <= b { for c in (l..=r).rev() { out.push(matrix[b as usize][c as usize]); } b -= 1; }
            if l <= r { for i in (t..=b).rev() { out.push(matrix[i as usize][l as usize]); } l += 1; }
        }
        out
    }
}
""",
    },
}

# Wrong-but-plausible solutions that must be rejected by the new harness features
BROKEN_NEW = [
    # returns an input node instead of a copy
    ("clone-graph", "python", "class Solution:\n    def cloneGraph(self, node):\n        return node\n", "wrong_answer", None),
    ("clone-graph", "java", "class Solution { public Node cloneGraph(Node node) { return node; } }\n", "wrong_answer", None),
    # stores the list on the instance instead of really encoding it (fresh instance on decode)
    ("encode-and-decode-strings", "python",
     "class Codec:\n    def encode(self, strs):\n        self.saved = strs\n        return ''\n    def decode(self, s):\n        return self.saved\n",
     "runtime_error", "saved"),
    # skips the encoding entirely
    ("encode-and-decode-strings", "javascript", "var encode = function(strs) { return strs; };\nvar decode = function(s) { return s; };\n",
     "runtime_error", "must return a string"),
    # a cycle makes a naive walk spin forever
    ("linked-list-cycle", "python", "class Solution:\n    def hasCycle(self, head):\n        while head:\n            head = head.next\n        return False\n",
     "time_limit", None),
    # a palindrome that's too short
    ("longest-palindromic-substring", "python", "class Solution:\n    def longestPalindrome(self, s):\n        return s[0]\n", "wrong_answer", None),
]
