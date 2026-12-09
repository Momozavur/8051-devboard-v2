#!/usr/bin/env python3
"""Group an ERC report by violation type, dropping the lib_symbol_issues noise."""
import collections
import re
import sys

SKIP = {"lib_symbol_issues"}


def main(path, want=None, limit=200):
    sheet = "/"
    kind = None
    out = collections.defaultdict(list)
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\*\*\*\*\* Sheet (.*)", line)
        if m:
            sheet = m.group(1).strip()
            continue
        m = re.match(r"\[([a-z_]+)\]: (.*)", line)
        if m:
            kind, msg = m.group(1), m.group(2).strip()
            continue
        m = re.match(r"\s*@\(([\d.]+) mm, ([\d.]+) mm\): (.*)", line)
        if m and kind and kind not in SKIP:
            out[kind].append((sheet, float(m.group(1)), float(m.group(2)),
                              m.group(3).strip(), msg))
    for k in sorted(out, key=lambda k: -len(out[k])):
        if want and k != want:
            continue
        print("## %s  (%d)" % (k, len(out[k])))
        for sheet, x, y, what, msg in out[k][:limit]:
            print("   %-28s (%7.2f,%7.2f)  %s" % (sheet[:28], x, y, what[:70]))
        print()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None,
         int(sys.argv[3]) if len(sys.argv) > 3 else 200)
