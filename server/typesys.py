"""Problem type system shared by every language backend.

Type strings used in problem files:
  int, long, double, bool, string, char      primitives
  T[]                                        array (int[], char[][], ...)
  List<T>                                    list   (List<List<int>>, ...)
  ListNode, TreeNode                         LeetCode-style linked list / binary tree
  Node                                       graph node (val, neighbors); value = 1-indexed adjacency list
  void                                       (return type only, with "outputArg")

Parameters may carry a "role" that the harness applies before the call:
  {"name": "pos", "type": "int", "role": "cycle", "target": "head"}   link the list's tail to node #pos
                                                                      (-1 = no cycle); not passed to the function
  {"name": "p", "type": "TreeNode", "role": "nodeIn", "target": "root"}  test value is an int; the function
                                                                      receives the node holding that value
A "design" problem has {"class": name, "ctor": [params], "methods": [{name, params, returns}]} instead of
name/params; tests are [operations, arguments] like LeetCode. With "roundtrip": [m1, m2] the test is one
value that goes through m1 on one instance and then m2 on a fresh instance (Encode and Decode Strings).

Test values are plain JSON: lists for arrays/lists, a JSON list for a ListNode
([1,2,3]) and a level-order list with nulls for a TreeNode ([3,9,20,null,null,15,7]).
"""
import re

PRIMS = ("int", "long", "double", "bool", "string", "char")
NODES = ("ListNode", "TreeNode", "Node")
INT_MIN, INT_MAX = -(2 ** 31), 2 ** 31 - 1
LONG_MIN, LONG_MAX = -(2 ** 63), 2 ** 63 - 1


class TypeError_(ValueError):
    pass


def parse_type(s):
    s = s.strip()
    if s.endswith("[]"):
        return ("arr", parse_type(s[:-2]))
    m = re.fullmatch(r"List\s*<(.*)>", s)
    if m:
        return ("list", parse_type(m.group(1)))
    if s in PRIMS:
        return ("prim", s)
    if s in NODES:
        return ("node", s)
    if s == "void":
        return ("void",)
    raise TypeError_("unknown type: %r" % s)


def is_seq(t):
    return t[0] in ("arr", "list")


def contains_double(t):
    if t[0] == "prim":
        return t[1] == "double"
    if is_seq(t):
        return contains_double(t[1])
    return False


def uses_node(t, name):
    if t[0] == "node":
        return t[1] == name
    if is_seq(t):
        return uses_node(t[1], name)
    return False


def check_value(t, v, path="value"):
    """Validate a JSON value against a type; raises TypeError_ with a readable message."""
    k = t[0]
    if k == "prim":
        p = t[1]
        if p in ("int", "long"):
            if isinstance(v, bool) or not isinstance(v, int):
                raise TypeError_("%s: expected an integer, got %r" % (path, v))
            lo, hi = (INT_MIN, INT_MAX) if p == "int" else (LONG_MIN, LONG_MAX)
            if not lo <= v <= hi:
                raise TypeError_("%s: %d is out of range for %s" % (path, v, p))
        elif p == "double":
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise TypeError_("%s: expected a number, got %r" % (path, v))
        elif p == "bool":
            if not isinstance(v, bool):
                raise TypeError_("%s: expected true/false, got %r" % (path, v))
        elif p == "string":
            if not isinstance(v, str):
                raise TypeError_("%s: expected a string, got %r" % (path, v))
        elif p == "char":
            if not isinstance(v, str) or len(v) != 1:
                raise TypeError_("%s: expected a single character, got %r" % (path, v))
            if ord(v) > 127:
                raise TypeError_("%s: only ASCII characters are supported" % path)
    elif is_seq(t):
        if not isinstance(v, list):
            raise TypeError_("%s: expected a list, got %r" % (path, v))
        for i, x in enumerate(v):
            check_value(t[1], x, "%s[%d]" % (path, i))
    elif k == "node":
        if not isinstance(v, list):
            raise TypeError_("%s: expected a list for %s, got %r" % (path, t[1], v))
        for i, x in enumerate(v):
            if t[1] == "Node":
                continue
            if t[1] == "ListNode" and (x is None or isinstance(x, bool) or not isinstance(x, int)):
                raise TypeError_("%s[%d]: ListNode values must be integers" % (path, i))
            if t[1] == "TreeNode" and x is not None and (isinstance(x, bool) or not isinstance(x, int)):
                raise TypeError_("%s[%d]: TreeNode values must be integers or null" % (path, i))
        if t[1] == "TreeNode" and v and v[0] is None:
            raise TypeError_("%s: a tree cannot start with null (use [] for an empty tree)" % path)
        if t[1] == "Node":
            n = len(v)
            for i, nb in enumerate(v):
                if not isinstance(nb, list) or any(isinstance(x, bool) or not isinstance(x, int) or not 1 <= x <= n for x in nb):
                    raise TypeError_("%s[%d]: neighbors must be a list of node numbers 1..%d" % (path, i, n))
                for x in nb:
                    if (i + 1) not in v[x - 1]:
                        raise TypeError_("%s: edge %d-%d must be listed on both nodes" % (path, i + 1, x))
    else:
        raise TypeError_("%s: cannot pass a value of type void" % path)


def snake(name):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name)
    return s.lower()


def tree_values(v):
    return {x for x in v if x is not None}


class Param:
    def __init__(self, d):
        self.name, self.type_s = d["name"], d["type"]
        self.t = parse_type(d["type"])
        self.role, self.target = d.get("role"), d.get("target")
        if self.role == "cycle" and (self.t != ("prim", "int") or not self.target):
            raise TypeError_("cycle params must be int with a target")
        if self.role == "nodeIn" and (self.t != ("node", "TreeNode") or not self.target):
            raise TypeError_("nodeIn params must be TreeNode with a target")
        if self.role not in (None, "cycle", "nodeIn"):
            raise TypeError_("unknown param role %r" % self.role)

    @property
    def value_type(self):
        """Type of the JSON test value (nodeIn params are given as the node's value)."""
        return ("prim", "int") if self.role == "nodeIn" else self.t

    @property
    def passed(self):
        return self.role != "cycle"

    def as_tuple(self):
        return (self.name, self.t, self.type_s)


class Method:
    def __init__(self, d):
        self.name = d["name"]
        self.params = [Param(p) for p in d.get("params", [])]
        self.ret_s = d.get("returns", "void")
        self.ret = parse_type(self.ret_s)
        self.mut = d.get("mut", True)


class FnSpec:
    """Parsed `function` block of a problem."""

    def __init__(self, d):
        self.design = "class" in d
        self.out_arg = None
        self.roundtrip = None
        if self.design:
            self.name = self.cls = d["class"]
            self.ctor = Method({"name": d["class"], "params": d.get("ctor", [])})
            self.methods = {m["name"]: Method(m) for m in d["methods"]}
            self.mlist = [self.methods[m["name"]] for m in d["methods"]]
            if d.get("roundtrip"):
                self.roundtrip = [self.methods[m] for m in d["roundtrip"]]
                first = self.roundtrip[0]
                self.P = first.params
                self.ret = self.roundtrip[-1].ret
                self.ret_s = self.roundtrip[-1].ret_s
            else:
                self.P = [Param({"name": "operations", "type": "string[]"}), Param({"name": "arguments", "type": "string[]"})]
                self.ret, self.ret_s = ("design",), "any[]"
            self.params = [p.as_tuple() for p in self.P]
            return
        self.name = d["name"]
        self.P = [Param(p) for p in d["params"]]
        self.params = [p.as_tuple() for p in self.P]
        names = [p.name for p in self.P]
        for p in self.P:
            if p.target is not None:
                if p.target not in names or names.index(p.target) >= names.index(p.name):
                    raise TypeError_("param %s: target must be an earlier parameter" % p.name)
                p.target_idx = names.index(p.target)
        self.ret_s = d.get("returns", "void")
        self.ret = parse_type(self.ret_s)
        if self.ret[0] == "void":
            oa = d.get("outputArg")
            if oa is None or oa not in names:
                raise TypeError_("void functions need an 'outputArg' naming a parameter")
            self.out_arg = names.index(oa)

    @property
    def result_type(self):
        return self.params[self.out_arg][1] if self.out_arg is not None else self.ret

    @property
    def call_params(self):
        """(index, Param) of the parameters actually passed to the user's function."""
        return [(k, p) for k, p in enumerate(self.P) if p.passed]

    @property
    def has_roles(self):
        return any(p.role for p in self.P)

    @property
    def is_ops(self):
        return self.design and self.roundtrip is None

    def signature(self):
        def ps(params):
            return ", ".join("%s: %s" % (p.name, p.type_s) for p in params if p.passed)
        if self.design:
            parts = ["%s(%s)" % (self.cls, ps(self.ctor.params))]
            parts += ["%s(%s) -> %s" % (m.name, ps(m.params), m.ret_s) for m in self.mlist]
            return "class " + "; ".join(parts)
        ret = self.ret_s if self.out_arg is None else "void (modifies %s in place)" % self.params[self.out_arg][0]
        return "%s(%s) -> %s" % (self.name, ps(self.P), ret)

    def client(self):
        """What the browser needs: parameter names/types for the inputs and a printable signature."""
        params = []
        for p in self.P:
            x = {"name": p.name, "type": p.type_s}
            if p.role == "cycle":
                x["type"] = "int"
                x["note"] = "test input only: the tail links to node #%s (-1 = no cycle)" % p.name
            elif p.role == "nodeIn":
                x["type"] = "int"
                x["note"] = "the value of a node in %s; your function receives that node" % p.target
            params.append(x)
        if self.is_ops:
            params[1]["type"] = "list[]"
        return {"name": self.name, "params": params, "returns": self.ret_s, "signature": self.signature(),
                "design": self.design}

    def _check_method_args(self, m, args, path):
        if not isinstance(args, list) or len(args) != len(m.params):
            raise TypeError_("%s: %s takes %d argument(s)" % (path, m.name, len(m.params)))
        for p, v in zip(m.params, args):
            check_value(p.value_type, v, "%s.%s" % (path, p.name))

    def check_args(self, args):
        if not isinstance(args, list) or len(args) != len(self.P):
            raise TypeError_("expected %d argument(s): %s" % (len(self.P), ", ".join(p.name for p in self.P)))
        if self.is_ops:
            ops, al = args
            check_value(("arr", ("prim", "string")), ops, "operations")
            if not isinstance(al, list) or len(al) != len(ops):
                raise TypeError_("arguments must be a list with one entry per operation")
            if not ops or ops[0] != self.cls:
                raise TypeError_("the first operation must be %r (the constructor)" % self.cls)
            for i, (op, a) in enumerate(zip(ops, al)):
                if i == 0:
                    self._check_method_args(self.ctor, a, "arguments[0]")
                    continue
                if op == self.cls:
                    raise TypeError_("operations[%d]: only the first operation may construct %s" % (i, self.cls))
                if op not in self.methods:
                    raise TypeError_("operations[%d]: unknown method %r" % (i, op))
                self._check_method_args(self.methods[op], a, "arguments[%d]" % i)
            return
        for p, v in zip(self.P, args):
            check_value(p.value_type, v, p.name)
        for k, p in enumerate(self.P):
            if p.role == "cycle":
                n = len(args[p.target_idx])
                if not -1 <= args[k] < n:
                    raise TypeError_("%s must be -1 or a node index 0..%d" % (p.name, n - 1))
            elif p.role == "nodeIn" and args[k] not in tree_values(args[p.target_idx]):
                raise TypeError_("%s = %r is not a value in %s" % (p.name, args[k], p.target))
