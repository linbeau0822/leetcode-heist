"""Problem type system shared by every language backend.

Type strings used in problem files:
  int, long, double, bool, string, char      primitives
  T[]                                        array (int[], char[][], ...)
  List<T>                                    list   (List<List<int>>, ...)
  ListNode, TreeNode                         LeetCode-style linked list / binary tree
  void                                       (return type only, with "outputArg")

Test values are plain JSON: lists for arrays/lists, a JSON list for a ListNode
([1,2,3]) and a level-order list with nulls for a TreeNode ([3,9,20,null,null,15,7]).
"""
import re

PRIMS = ("int", "long", "double", "bool", "string", "char")
NODES = ("ListNode", "TreeNode")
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
            if t[1] == "ListNode" and (x is None or isinstance(x, bool) or not isinstance(x, int)):
                raise TypeError_("%s[%d]: ListNode values must be integers" % (path, i))
            if t[1] == "TreeNode" and x is not None and (isinstance(x, bool) or not isinstance(x, int)):
                raise TypeError_("%s[%d]: TreeNode values must be integers or null" % (path, i))
        if t[1] == "TreeNode" and v and v[0] is None:
            raise TypeError_("%s: a tree cannot start with null (use [] for an empty tree)" % path)
    else:
        raise TypeError_("%s: cannot pass a value of type void" % path)


def snake(name):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name)
    return s.lower()


class FnSpec:
    """Parsed `function` block of a problem."""

    def __init__(self, d):
        self.name = d["name"]
        self.params = [(p["name"], parse_type(p["type"]), p["type"]) for p in d["params"]]
        self.ret_s = d.get("returns", "void")
        self.ret = parse_type(self.ret_s)
        self.out_arg = None
        if self.ret[0] == "void":
            oa = d.get("outputArg")
            names = [p[0] for p in self.params]
            if oa is None or oa not in names:
                raise TypeError_("void functions need an 'outputArg' naming a parameter")
            self.out_arg = names.index(oa)

    @property
    def result_type(self):
        return self.params[self.out_arg][1] if self.out_arg is not None else self.ret

    def check_args(self, args):
        if not isinstance(args, list) or len(args) != len(self.params):
            raise TypeError_("expected %d argument(s): %s" % (
                len(self.params), ", ".join(p[0] for p in self.params)))
        for (n, t, _), v in zip(self.params, args):
            check_value(t, v, n)
