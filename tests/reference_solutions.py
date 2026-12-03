"""Known-good solutions used by tests/selftest.py to verify every language harness."""

SOLUTIONS = {
    "two-sum": {
        "python": """class Solution:
    def twoSum(self, nums: List[int], target: int) -> List[int]:
        seen = {}
        for i, x in enumerate(nums):
            if target - x in seen:
                return [seen[target - x], i]
            seen[x] = i
""",
        "javascript": """var twoSum = function(nums, target) {
    const m = new Map();
    for (let i = 0; i < nums.length; i++) {
        if (m.has(target - nums[i])) return [m.get(target - nums[i]), i];
        m.set(nums[i], i);
    }
    return [];
};
""",
        "java": """import java.util.HashMap;

class Solution {
    public int[] twoSum(int[] nums, int target) {
        HashMap<Integer, Integer> m = new HashMap<>();
        for (int i = 0; i < nums.length; i++) {
            Integer j = m.get(target - nums[i]);
            if (j != null) return new int[]{j, i};
            m.put(nums[i], i);
        }
        return new int[0];
    }
}
""",
        "kotlin": """class Solution {
    fun twoSum(nums: IntArray, target: Int): IntArray {
        val m = HashMap<Int, Int>()
        for (i in nums.indices) {
            val j = m[target - nums[i]]
            if (j != null) return intArrayOf(j, i)
            m[nums[i]] = i
        }
        return intArrayOf()
    }
}
""",
        "cpp": """class Solution {
public:
    vector<int> twoSum(vector<int>& nums, int target) {
        unordered_map<int, int> m;
        for (int i = 0; i < (int)nums.size(); i++) {
            auto it = m.find(target - nums[i]);
            if (it != m.end()) return {it->second, i};
            m[nums[i]] = i;
        }
        return {};
    }
};
""",
        "go": """import "fmt"

func twoSum(nums []int, target int) []int {
    m := map[int]int{}
    for i, x := range nums {
        if j, ok := m[target-x]; ok {
            return []int{j, i}
        }
        m[x] = i
    }
    fmt.Println("not found")
    return nil
}
""",
        "rust": """use std::collections::HashMap;

impl Solution {
    pub fn two_sum(nums: Vec<i32>, target: i32) -> Vec<i32> {
        let mut m = HashMap::new();
        for (i, &x) in nums.iter().enumerate() {
            if let Some(&j) = m.get(&(target - x)) {
                return vec![j as i32, i as i32];
            }
            m.insert(x, i);
        }
        vec![]
    }
}
""",
    },
    "valid-parentheses": {
        "python": """class Solution:
    def isValid(self, s: str) -> bool:
        st, p = [], {')': '(', ']': '[', '}': '{'}
        for c in s:
            if c in p:
                if not st or st.pop() != p[c]:
                    return False
            else:
                st.append(c)
        return not st
""",
        "javascript": """var isValid = function(s) {
    const st = [], p = {')': '(', ']': '[', '}': '{'};
    for (const c of s) {
        if (p[c]) { if (st.pop() !== p[c]) return false; }
        else st.push(c);
    }
    return st.length === 0;
};
""",
        "java": """class Solution {
    public boolean isValid(String s) {
        Deque<Character> st = new ArrayDeque<>();
        for (char c : s.toCharArray()) {
            if (c == '(' || c == '[' || c == '{') st.push(c);
            else {
                if (st.isEmpty()) return false;
                char o = st.pop();
                if ((c == ')' && o != '(') || (c == ']' && o != '[') || (c == '}' && o != '{')) return false;
            }
        }
        return st.isEmpty();
    }
}
""",
        "kotlin": """class Solution {
    fun isValid(s: String): Boolean {
        val st = ArrayDeque<Char>()
        val p = mapOf(')' to '(', ']' to '[', '}' to '{')
        for (c in s) {
            val o = p[c]
            if (o == null) st.addLast(c)
            else if (st.isEmpty() || st.removeLast() != o) return false
        }
        return st.isEmpty()
    }
}
""",
        "cpp": """class Solution {
public:
    bool isValid(string s) {
        stack<char> st;
        for (char c : s) {
            if (c == '(' || c == '[' || c == '{') st.push(c);
            else {
                if (st.empty()) return false;
                char o = st.top(); st.pop();
                if ((c == ')' && o != '(') || (c == ']' && o != '[') || (c == '}' && o != '{')) return false;
            }
        }
        return st.empty();
    }
};
""",
        "go": """func isValid(s string) bool {
    st := []byte{}
    p := map[byte]byte{')': '(', ']': '[', '}': '{'}
    for i := 0; i < len(s); i++ {
        c := s[i]
        if o, ok := p[c]; ok {
            if len(st) == 0 || st[len(st)-1] != o {
                return false
            }
            st = st[:len(st)-1]
        } else {
            st = append(st, c)
        }
    }
    return len(st) == 0
}
""",
        "rust": """impl Solution {
    pub fn is_valid(s: String) -> bool {
        let mut st = Vec::new();
        for c in s.chars() {
            match c {
                '(' | '[' | '{' => st.push(c),
                _ => {
                    let o = st.pop();
                    let ok = match c { ')' => o == Some('('), ']' => o == Some('['), '}' => o == Some('{'), _ => false };
                    if !ok { return false; }
                }
            }
        }
        st.is_empty()
    }
}
""",
    },
    "group-anagrams": {
        "python": """class Solution:
    def groupAnagrams(self, strs: List[str]) -> List[List[str]]:
        g = defaultdict(list)
        for s in strs:
            g[''.join(sorted(s))].append(s)
        return list(g.values())
""",
        "javascript": """var groupAnagrams = function(strs) {
    const m = new Map();
    for (const s of strs) {
        const k = s.split('').sort().join('');
        if (!m.has(k)) m.set(k, []);
        m.get(k).push(s);
    }
    return [...m.values()];
};
""",
        "java": """class Solution {
    public List<List<String>> groupAnagrams(String[] strs) {
        Map<String, List<String>> m = new HashMap<>();
        for (String s : strs) {
            char[] c = s.toCharArray();
            Arrays.sort(c);
            m.computeIfAbsent(new String(c), k -> new ArrayList<>()).add(s);
        }
        return new ArrayList<>(m.values());
    }
}
""",
        "kotlin": """class Solution {
    fun groupAnagrams(strs: Array<String>): List<List<String>> {
        return strs.groupBy { it.toCharArray().sorted().joinToString("") }.values.toList()
    }
}
""",
        "cpp": """class Solution {
public:
    vector<vector<string>> groupAnagrams(vector<string>& strs) {
        unordered_map<string, vector<string>> m;
        for (auto& s : strs) { string k = s; sort(k.begin(), k.end()); m[k].push_back(s); }
        vector<vector<string>> r;
        for (auto& [k, v] : m) r.push_back(v);
        return r;
    }
};
""",
        "go": """import (
    "sort"
)

func groupAnagrams(strs []string) [][]string {
    m := map[string][]string{}
    order := []string{}
    for _, s := range strs {
        b := []byte(s)
        sort.Slice(b, func(i, j int) bool { return b[i] < b[j] })
        k := string(b)
        if _, ok := m[k]; !ok {
            order = append(order, k)
        }
        m[k] = append(m[k], s)
    }
    r := [][]string{}
    for _, k := range order {
        r = append(r, m[k])
    }
    return r
}
""",
        "rust": """use std::collections::HashMap;

impl Solution {
    pub fn group_anagrams(strs: Vec<String>) -> Vec<Vec<String>> {
        let mut m: HashMap<String, Vec<String>> = HashMap::new();
        for s in strs {
            let mut c: Vec<char> = s.chars().collect();
            c.sort();
            m.entry(c.into_iter().collect()).or_default().push(s);
        }
        m.into_values().collect()
    }
}
""",
    },
    "reverse-linked-list": {
        "python": """class Solution:
    def reverseList(self, head: Optional[ListNode]) -> Optional[ListNode]:
        prev = None
        while head:
            head.next, prev, head = prev, head, head.next
        return prev
""",
        "javascript": """var reverseList = function(head) {
    let prev = null;
    while (head) { const n = head.next; head.next = prev; prev = head; head = n; }
    return prev;
};
""",
        "java": """class Solution {
    public ListNode reverseList(ListNode head) {
        ListNode prev = null;
        while (head != null) { ListNode n = head.next; head.next = prev; prev = head; head = n; }
        return prev;
    }
}
""",
        "kotlin": """class Solution {
    fun reverseList(head: ListNode?): ListNode? {
        var prev: ListNode? = null
        var cur = head
        while (cur != null) { val n = cur.next; cur.next = prev; prev = cur; cur = n }
        return prev
    }
}
""",
        "cpp": """class Solution {
public:
    ListNode* reverseList(ListNode* head) {
        ListNode* prev = nullptr;
        while (head) { ListNode* n = head->next; head->next = prev; prev = head; head = n; }
        return prev;
    }
};
""",
        "go": """func reverseList(head *ListNode) *ListNode {
    var prev *ListNode
    for head != nil {
        head.Next, prev, head = prev, head, head.Next
    }
    return prev
}
""",
        "rust": """impl Solution {
    pub fn reverse_list(head: Option<Box<ListNode>>) -> Option<Box<ListNode>> {
        let mut prev = None;
        let mut cur = head;
        while let Some(mut n) = cur {
            cur = n.next.take();
            n.next = prev;
            prev = Some(n);
        }
        prev
    }
}
""",
    },
    "invert-binary-tree": {
        "python": """class Solution:
    def invertTree(self, root: Optional[TreeNode]) -> Optional[TreeNode]:
        if root:
            root.left, root.right = self.invertTree(root.right), self.invertTree(root.left)
        return root
""",
        "javascript": """var invertTree = function(root) {
    if (!root) return null;
    [root.left, root.right] = [invertTree(root.right), invertTree(root.left)];
    return root;
};
""",
        "java": """class Solution {
    public TreeNode invertTree(TreeNode root) {
        if (root == null) return null;
        TreeNode l = invertTree(root.left);
        root.left = invertTree(root.right);
        root.right = l;
        return root;
    }
}
""",
        "kotlin": """class Solution {
    fun invertTree(root: TreeNode?): TreeNode? {
        if (root == null) return null
        val l = invertTree(root.left)
        root.left = invertTree(root.right)
        root.right = l
        return root
    }
}
""",
        "cpp": """class Solution {
public:
    TreeNode* invertTree(TreeNode* root) {
        if (!root) return nullptr;
        swap(root->left, root->right);
        invertTree(root->left);
        invertTree(root->right);
        return root;
    }
};
""",
        "go": """func invertTree(root *TreeNode) *TreeNode {
    if root == nil {
        return nil
    }
    root.Left, root.Right = invertTree(root.Right), invertTree(root.Left)
    return root
}
""",
        "rust": """use std::rc::Rc;
use std::cell::RefCell;
impl Solution {
    pub fn invert_tree(root: Option<Rc<RefCell<TreeNode>>>) -> Option<Rc<RefCell<TreeNode>>> {
        if let Some(n) = root.clone() {
            let mut b = n.borrow_mut();
            let l = b.left.take();
            let r = b.right.take();
            b.left = Self::invert_tree(r);
            b.right = Self::invert_tree(l);
        }
        root
    }
}
""",
    },
    "number-of-islands": {
        "python": """class Solution:
    def numIslands(self, grid: List[List[str]]) -> int:
        h, w = len(grid), len(grid[0])
        def dfs(r, c):
            if 0 <= r < h and 0 <= c < w and grid[r][c] == '1':
                grid[r][c] = '0'
                dfs(r + 1, c); dfs(r - 1, c); dfs(r, c + 1); dfs(r, c - 1)
        n = 0
        for r in range(h):
            for c in range(w):
                if grid[r][c] == '1':
                    n += 1
                    dfs(r, c)
        return n
""",
        "javascript": """var numIslands = function(grid) {
    const h = grid.length, w = grid[0].length;
    const dfs = (r, c) => {
        if (r < 0 || c < 0 || r >= h || c >= w || grid[r][c] !== '1') return;
        grid[r][c] = '0';
        dfs(r + 1, c); dfs(r - 1, c); dfs(r, c + 1); dfs(r, c - 1);
    };
    let n = 0;
    for (let r = 0; r < h; r++) for (let c = 0; c < w; c++) if (grid[r][c] === '1') { n++; dfs(r, c); }
    return n;
};
""",
        "java": """class Solution {
    public int numIslands(char[][] grid) {
        int n = 0;
        for (int r = 0; r < grid.length; r++)
            for (int c = 0; c < grid[0].length; c++)
                if (grid[r][c] == '1') { n++; dfs(grid, r, c); }
        return n;
    }
    void dfs(char[][] g, int r, int c) {
        if (r < 0 || c < 0 || r >= g.length || c >= g[0].length || g[r][c] != '1') return;
        g[r][c] = '0';
        dfs(g, r + 1, c); dfs(g, r - 1, c); dfs(g, r, c + 1); dfs(g, r, c - 1);
    }
}
""",
        "kotlin": """class Solution {
    fun numIslands(grid: Array<CharArray>): Int {
        var n = 0
        for (r in grid.indices) for (c in grid[0].indices) if (grid[r][c] == '1') { n++; dfs(grid, r, c) }
        return n
    }
    private fun dfs(g: Array<CharArray>, r: Int, c: Int) {
        if (r < 0 || c < 0 || r >= g.size || c >= g[0].size || g[r][c] != '1') return
        g[r][c] = '0'
        dfs(g, r + 1, c); dfs(g, r - 1, c); dfs(g, r, c + 1); dfs(g, r, c - 1)
    }
}
""",
        "cpp": """class Solution {
    void dfs(vector<vector<char>>& g, int r, int c) {
        if (r < 0 || c < 0 || r >= (int)g.size() || c >= (int)g[0].size() || g[r][c] != '1') return;
        g[r][c] = '0';
        dfs(g, r + 1, c); dfs(g, r - 1, c); dfs(g, r, c + 1); dfs(g, r, c - 1);
    }
public:
    int numIslands(vector<vector<char>>& grid) {
        int n = 0;
        for (int r = 0; r < (int)grid.size(); r++)
            for (int c = 0; c < (int)grid[0].size(); c++)
                if (grid[r][c] == '1') { n++; dfs(grid, r, c); }
        return n;
    }
};
""",
        "go": """func numIslands(grid [][]byte) int {
    var dfs func(r, c int)
    dfs = func(r, c int) {
        if r < 0 || c < 0 || r >= len(grid) || c >= len(grid[0]) || grid[r][c] != '1' {
            return
        }
        grid[r][c] = '0'
        dfs(r+1, c); dfs(r-1, c); dfs(r, c+1); dfs(r, c-1)
    }
    n := 0
    for r := range grid {
        for c := range grid[r] {
            if grid[r][c] == '1' {
                n++
                dfs(r, c)
            }
        }
    }
    return n
}
""",
        "rust": """impl Solution {
    pub fn num_islands(grid: Vec<Vec<char>>) -> i32 {
        let mut g = grid;
        let (h, w) = (g.len(), g[0].len());
        let mut n = 0;
        for r in 0..h {
            for c in 0..w {
                if g[r][c] != '1' { continue; }
                n += 1;
                let mut st = vec![(r, c)];
                g[r][c] = '0';
                while let Some((y, x)) = st.pop() {
                    let nb = [(y + 1, x), (y.wrapping_sub(1), x), (y, x + 1), (y, x.wrapping_sub(1))];
                    for &(ny, nx) in nb.iter() {
                        if ny < h && nx < w && g[ny][nx] == '1' { g[ny][nx] = '0'; st.push((ny, nx)); }
                    }
                }
            }
        }
        n
    }
}
""",
    },
    "rotate-image": {
        "python": """class Solution:
    def rotate(self, matrix: List[List[int]]) -> None:
        matrix[:] = [list(r) for r in zip(*matrix[::-1])]
""",
        "javascript": """var rotate = function(matrix) {
    const n = matrix.length;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) [matrix[i][j], matrix[j][i]] = [matrix[j][i], matrix[i][j]];
    for (const row of matrix) row.reverse();
};
""",
        "java": """class Solution {
    public void rotate(int[][] m) {
        int n = m.length;
        for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) { int t = m[i][j]; m[i][j] = m[j][i]; m[j][i] = t; }
        for (int[] row : m) for (int a = 0, b = n - 1; a < b; a++, b--) { int t = row[a]; row[a] = row[b]; row[b] = t; }
    }
}
""",
        "kotlin": """class Solution {
    fun rotate(matrix: Array<IntArray>): Unit {
        val n = matrix.size
        for (i in 0 until n) for (j in i + 1 until n) { val t = matrix[i][j]; matrix[i][j] = matrix[j][i]; matrix[j][i] = t }
        for (row in matrix) row.reverse()
    }
}
""",
        "cpp": """class Solution {
public:
    void rotate(vector<vector<int>>& matrix) {
        int n = matrix.size();
        for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) swap(matrix[i][j], matrix[j][i]);
        for (auto& row : matrix) reverse(row.begin(), row.end());
    }
};
""",
        "go": """func rotate(matrix [][]int) {
    n := len(matrix)
    for i := 0; i < n; i++ {
        for j := i + 1; j < n; j++ {
            matrix[i][j], matrix[j][i] = matrix[j][i], matrix[i][j]
        }
    }
    for _, row := range matrix {
        for a, b := 0, n-1; a < b; a, b = a+1, b-1 {
            row[a], row[b] = row[b], row[a]
        }
    }
}
""",
        "rust": """impl Solution {
    pub fn rotate(matrix: &mut Vec<Vec<i32>>) {
        let n = matrix.len();
        for i in 0..n { for j in i + 1..n { let t = matrix[i][j]; matrix[i][j] = matrix[j][i]; matrix[j][i] = t; } }
        for row in matrix.iter_mut() { row.reverse(); }
    }
}
""",
    },
    "median-of-two-sorted-arrays": {
        "python": """class Solution:
    def findMedianSortedArrays(self, nums1: List[int], nums2: List[int]) -> float:
        m = sorted(nums1 + nums2)
        n = len(m)
        return m[n // 2] if n % 2 else (m[n // 2 - 1] + m[n // 2]) / 2
""",
        "javascript": """var findMedianSortedArrays = function(a, b) {
    const m = a.concat(b).sort((x, y) => x - y), n = m.length;
    return n % 2 ? m[n >> 1] : (m[n / 2 - 1] + m[n / 2]) / 2;
};
""",
        "java": """class Solution {
    public double findMedianSortedArrays(int[] a, int[] b) {
        int[] m = new int[a.length + b.length];
        System.arraycopy(a, 0, m, 0, a.length);
        System.arraycopy(b, 0, m, a.length, b.length);
        Arrays.sort(m);
        int n = m.length;
        return n % 2 == 1 ? m[n / 2] : (m[n / 2 - 1] + m[n / 2]) / 2.0;
    }
}
""",
        "kotlin": """class Solution {
    fun findMedianSortedArrays(nums1: IntArray, nums2: IntArray): Double {
        val m = (nums1 + nums2).sorted()
        val n = m.size
        return if (n % 2 == 1) m[n / 2].toDouble() else (m[n / 2 - 1] + m[n / 2]) / 2.0
    }
}
""",
        "cpp": """class Solution {
public:
    double findMedianSortedArrays(vector<int>& a, vector<int>& b) {
        vector<int> m(a); m.insert(m.end(), b.begin(), b.end());
        sort(m.begin(), m.end());
        int n = m.size();
        return n % 2 ? m[n / 2] : (m[n / 2 - 1] + m[n / 2]) / 2.0;
    }
};
""",
        "go": """func findMedianSortedArrays(nums1 []int, nums2 []int) float64 {
    m := append(append([]int{}, nums1...), nums2...)
    sort.Ints(m)
    n := len(m)
    if n%2 == 1 {
        return float64(m[n/2])
    }
    return float64(m[n/2-1]+m[n/2]) / 2
}
""",
        "rust": """impl Solution {
    pub fn find_median_sorted_arrays(nums1: Vec<i32>, nums2: Vec<i32>) -> f64 {
        let mut v = [nums1, nums2].concat();
        v.sort();
        let n = v.len();
        if n % 2 == 1 { v[n / 2] as f64 } else { (v[n / 2 - 1] + v[n / 2]) as f64 / 2.0 }
    }
}
""",
    },
    "merge-k-sorted-lists": {
        "python": """class Solution:
    def mergeKLists(self, lists: List[Optional[ListNode]]) -> Optional[ListNode]:
        h = [(n.val, i, n) for i, n in enumerate(lists) if n]
        heapify(h)
        dummy = tail = ListNode()
        while h:
            v, i, n = heappop(h)
            tail.next = n; tail = n
            if n.next:
                heappush(h, (n.next.val, i, n.next))
        return dummy.next
""",
        "javascript": """var mergeKLists = function(lists) {
    const vals = [];
    for (let n of lists) while (n) { vals.push(n.val); n = n.next; }
    vals.sort((a, b) => a - b);
    let head = null;
    for (let i = vals.length - 1; i >= 0; i--) head = new ListNode(vals[i], head);
    return head;
};
""",
        "java": """import java.util.PriorityQueue;

class Solution {
    public ListNode mergeKLists(ListNode[] lists) {
        PriorityQueue<ListNode> pq = new PriorityQueue<>((a, b) -> Integer.compare(a.val, b.val));
        for (ListNode n : lists) if (n != null) pq.add(n);
        ListNode dummy = new ListNode(), tail = dummy;
        while (!pq.isEmpty()) {
            ListNode n = pq.poll();
            tail.next = n; tail = n;
            if (n.next != null) pq.add(n.next);
        }
        return dummy.next;
    }
}
""",
        "kotlin": """import java.util.PriorityQueue

class Solution {
    fun mergeKLists(lists: Array<ListNode?>): ListNode? {
        val pq = PriorityQueue<ListNode>(compareBy { it.`val` })
        for (n in lists) if (n != null) pq.add(n)
        val dummy = ListNode(0)
        var tail = dummy
        while (pq.isNotEmpty()) {
            val n = pq.poll()
            tail.next = n
            tail = n
            n.next?.let { pq.add(it) }
        }
        return dummy.next
    }
}
""",
        "cpp": """class Solution {
public:
    ListNode* mergeKLists(vector<ListNode*>& lists) {
        auto cmp = [](ListNode* a, ListNode* b) { return a->val > b->val; };
        priority_queue<ListNode*, vector<ListNode*>, decltype(cmp)> pq(cmp);
        for (auto n : lists) if (n) pq.push(n);
        ListNode dummy; ListNode* tail = &dummy;
        while (!pq.empty()) {
            ListNode* n = pq.top(); pq.pop();
            tail->next = n; tail = n;
            if (n->next) pq.push(n->next);
        }
        return dummy.next;
    }
};
""",
        "go": """func mergeKLists(lists []*ListNode) *ListNode {
    vals := []int{}
    for _, n := range lists {
        for ; n != nil; n = n.Next {
            vals = append(vals, n.Val)
        }
    }
    sort.Ints(vals)
    var head *ListNode
    for i := len(vals) - 1; i >= 0; i-- {
        head = &ListNode{Val: vals[i], Next: head}
    }
    return head
}
""",
        "rust": """impl Solution {
    pub fn merge_k_lists(lists: Vec<Option<Box<ListNode>>>) -> Option<Box<ListNode>> {
        let mut vals = Vec::new();
        for mut l in lists {
            while let Some(n) = l { vals.push(n.val); l = n.next; }
        }
        vals.sort();
        let mut head = None;
        for &v in vals.iter().rev() { let mut n = Box::new(ListNode::new(v)); n.next = head; head = Some(n); }
        head
    }
}
""",
    },
}

# Deliberately broken programs: (problem, lang, code, expected status, substring expected in output)
BROKEN = [
    ("two-sum", "python", "class Solution:\n    def twoSum(self, nums, target):\n        return [0, 0]\n", "wrong_answer", None),
    ("two-sum", "python", "class Solution:\n    def twoSum(self, nums, target):\n        print('debug', len(nums))\n        return nums[100]\n", "runtime_error", "solution.py\", line 4"),
    ("two-sum", "javascript", "var twoSum = function(nums, target) {\n  while (true) {}\n};\n", "time_limit", None),
    ("two-sum", "java", "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        return nums.length\n    }\n}\n", "compile_error", "Solution.java:3"),
    ("two-sum", "cpp", "class Solution {\npublic:\n    vector<int> twoSum(vector<int>& nums, int target) {\n        int* p = nullptr;\n        return {*p, 1};\n    }\n};\n", "runtime_error", None),
    ("two-sum", "cpp", "class Solution {\npublic:\n    vector<int> twoSum(vector<int>& nums, int target) {\n        return undefined_name;\n    }\n};\n", "compile_error", "solution.cpp:4"),
    ("two-sum", "go", "func twoSum(nums []int, target int) []int {\n    return []int{nums[99999]}\n}\n", "runtime_error", "solution.go:2"),
    ("two-sum", "rust", "impl Solution {\n    pub fn two_sum(nums: Vec<i32>, target: i32) -> Vec<i32> {\n        let x: i32 = \"no\";\n        vec![]\n    }\n}\n", "compile_error", "solution.rs:3"),
    ("two-sum", "rust", "impl Solution {\n    pub fn two_sum(nums: Vec<i32>, target: i32) -> Vec<i32> {\n        vec![nums[99999]]\n    }\n}\n", "runtime_error", "solution.rs:3"),
    ("two-sum", "java", "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        return new int[]{nums[99999]};\n    }\n}\n", "runtime_error", "ArrayIndexOutOfBounds"),
]
