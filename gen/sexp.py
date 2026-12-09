"""Minimal S-expression reader/writer for KiCad files."""


class Sym(str):
    """A bare symbol (unquoted atom)."""
    __slots__ = ()


def parse(text):
    """Parse an S-expression document into nested lists.

    Returns a list of top-level forms.
    """
    i = 0
    n = len(text)
    stack = []
    out = []
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
            continue
        if c == "(":
            node = []
            if stack:
                stack[-1].append(node)
            else:
                out.append(node)
            stack.append(node)
            i += 1
            continue
        if c == ")":
            stack.pop()
            i += 1
            continue
        if c == '"':
            i += 1
            buf = []
            while i < n:
                ch = text[i]
                if ch == "\\":
                    nxt = text[i + 1]
                    buf.append({"n": "\n", "t": "\t", "r": "\r"}.get(nxt, nxt))
                    i += 2
                    continue
                if ch == '"':
                    i += 1
                    break
                buf.append(ch)
                i += 1
            stack[-1].append("".join(buf))
            continue
        # bare atom
        j = i
        while j < n and text[j] not in ' \t\r\n()"':
            j += 1
        stack[-1].append(Sym(text[i:j]))
        i = j
    return out


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")


def dump(node, indent=0, tab="\t"):
    """Serialize a nested list back to KiCad-style S-expression text."""
    pad = tab * indent
    if isinstance(node, Sym):
        return pad + str(node)
    if isinstance(node, str):
        return pad + '"' + esc(node) + '"'
    if isinstance(node, bool):
        return pad + ("yes" if node else "no")
    if isinstance(node, float):
        t = ("%.6f" % node).rstrip("0").rstrip(".")
        return pad + (t if t else "0")
    if isinstance(node, int):
        return pad + str(node)
    if not isinstance(node, (list, tuple)):
        raise TypeError("cannot dump %r" % (node,))
    if not node:
        return pad + "()"
    head = node[0]
    rest = node[1:]
    # Short, scalar-only forms go on one line.
    if all(not isinstance(x, (list, tuple)) for x in rest):
        parts = [dump(x, 0, tab) for x in rest]
        return pad + "(" + dump(head, 0, tab) + ("".join(" " + p for p in parts)) + ")"
    lines = [pad + "(" + dump(head, 0, tab)]
    for x in rest:
        if isinstance(x, (list, tuple)):
            lines.append(dump(x, indent + 1, tab))
        else:
            lines.append(tab * (indent + 1) + dump(x, 0, tab))
    lines.append(pad + ")")
    return "\n".join(lines)


def find(node, key):
    """First child form whose head is `key`."""
    for x in node[1:] if node and not isinstance(node[0], (list, tuple)) else node:
        if isinstance(x, (list, tuple)) and x and str(x[0]) == key:
            return x
    return None


def findall(node, key):
    body = node[1:] if node and not isinstance(node[0], (list, tuple)) else node
    return [x for x in body if isinstance(x, (list, tuple)) and x and str(x[0]) == key]


def num(x):
    return float(x)
