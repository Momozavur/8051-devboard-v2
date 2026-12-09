"""Parse the KiCad s-expression netlist into what the board generator needs."""
import re

FPDIRS = None  # set by the caller


def components(path):
    """ref -> dict(value, footprint, path, sheet)."""
    txt = open(path, encoding="utf-8").read()
    body = txt[txt.index("(components"):txt.index("(libparts")]
    out = {}
    for blk in re.split(r'\n\t\t\(comp\n', body)[1:]:
        ref = re.search(r'\(ref "([^"]+)"\)', blk).group(1)
        val = re.search(r'\(value "([^"]*)"\)', blk)
        fp = re.search(r'\(footprint "([^"]*)"\)', blk)
        fl = {}
        fb = re.search(r'\(fields\n(.*?)\n\t\t\t\)', blk, re.S)
        if fb:
            # An empty field is written as (field (name "X")) with no value;
            # it still exists on the symbol, so it has to exist here too.
            for fm in re.finditer(
                    r'\(field\s*\(name "([^"]+)"\)(?:\s*"([^"]*)")?\s*\)',
                    fb.group(1)):
                fl[fm.group(1)] = fm.group(2) or ""
        ds = re.search(r'\(datasheet "([^"]*)"\)', blk)
        if ds and ds.group(1) not in ("", "~"):
            fl.setdefault("Datasheet", ds.group(1))
        sp = re.search(r'\(sheetpath\n\s*\(names "([^"]*)"\)\n\s*\(tstamps "([^"]*)"\)', blk)
        ts = re.search(r'\n\t\t\t\(tstamps "([0-9a-f-]+)"\)', blk)
        out[ref] = {
            "value": val.group(1) if val else "",
            "footprint": fp.group(1) if fp else "",
            "sheet": sp.group(1).strip("/") if sp else "",
            "path": (sp.group(2) if sp else "/") + (ts.group(1) if ts else ""),
            "fields": fl,
        }
    return out


def nets(path):
    """net name -> [(ref, pad), ...], in netlist order."""
    txt = open(path, encoding="utf-8").read()
    body = txt[txt.index("(nets"):]
    out = {}
    for m in re.finditer(
            r'\(net\n\s*\(code "\d+"\)\n\s*\(name "([^"]*)"\)(.*?)\n\t\t\)', body, re.S):
        out[m.group(1)] = re.findall(
            r'\(ref "([^"]+)"\)\n\s*\(pin "([^"]+)"\)', m.group(2))
    return out


def sheet_positions(paths):
    """ref -> (x, y) on its schematic sheet, for layout hints.

    Where a part is drawn says what it belongs to, which is exactly what a
    netlist cannot say about a decoupling capacitor.
    """
    out = {}
    pat = re.compile(r'\(symbol\n\s*\(lib_id "[^"]*"\)\n\s*'
                     r'\(at ([-\d.]+) ([-\d.]+) [-\d.]+\)(.*?)'
                     r'\(property\s+"Reference"\s+"([^"]+)"', re.S)
    for path in paths:
        txt = open(path, encoding="utf-8").read()
        for m in pat.finditer(txt):
            ref = m.group(4)
            if ref.startswith("#") or len(m.group(3)) > 2000:
                continue
            out[ref] = (float(m.group(1)), float(m.group(2)))
    return out
