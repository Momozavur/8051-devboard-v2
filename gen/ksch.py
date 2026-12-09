"""Build KiCad 10 schematic files programmatically.

Loads real symbol definitions from .kicad_sym libraries, embeds them in the
generated .kicad_sch, and computes pin coordinates so wires can be attached
deterministically.
"""

import math
import os
import re
import uuid as _uuid

from sexp import Sym, parse, dump, find, findall

KICAD_SYMBOL_DIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
SCH_VERSION = 20260306

_rng = _uuid.UUID("3f2d1a60-0000-4000-8000-000000000000")


class _Counter:
    def __init__(self):
        self.n = 0

    def next(self):
        self.n += 1
        return self.n


_uid_counter = _Counter()


def uid(seed=None):
    """Deterministic UUIDs so regenerating a sheet produces a stable diff."""
    if seed is None:
        seed = "auto-%d" % _uid_counter.next()
    return str(_uuid.uuid5(_rng, str(seed)))


# ---------------------------------------------------------------- symbol libs

class Lib:
    def __init__(self, dirs=None):
        self.dirs = list(dirs or [KICAD_SYMBOL_DIR])
        self._libs = {}      # libname -> {symname: sexp}
        self._cache = {}     # lib_id -> resolved sexp

    def _load(self, libname):
        if libname in self._libs:
            return self._libs[libname]
        for d in self.dirs:
            p = os.path.join(d, libname + ".kicad_sym")
            if os.path.exists(p):
                forms = parse(open(p).read())
                syms = {}
                for s in findall(forms[0], "symbol"):
                    syms[str(s[1])] = s
                self._libs[libname] = syms
                return syms
        raise KeyError("symbol library not found: %s (searched %s)" % (libname, self.dirs))

    def get(self, lib_id):
        """Return the symbol sexp for 'Lib:Name', with `extends` resolved."""
        if lib_id in self._cache:
            return self._cache[lib_id]
        libname, symname = lib_id.split(":", 1)
        syms = self._load(libname)
        if symname not in syms:
            raise KeyError("symbol %r not in library %r" % (symname, libname))
        s = syms[symname]
        ext = find(s, "extends")
        if ext is not None:
            parent = self.get("%s:%s" % (libname, str(ext[1])))
            s = _merge_extends(s, parent)
        self._cache[lib_id] = s
        return s

    def embed(self, lib_id):
        """Symbol sexp renamed to the full lib_id, ready for the lib_symbols block."""
        s = self.get(lib_id)
        out = [Sym("symbol"), lib_id] + [x for x in s[2:]]
        return _rename_subsymbols(out, lib_id.split(":", 1)[1])


def _merge_extends(child, parent):
    """Child inherits the parent's graphics/pins; its own properties win."""
    out = [Sym("symbol"), child[1]]
    child_props = {str(p[1]) for p in findall(child, "property")}
    seen_heads = set()
    for x in child[2:]:
        if isinstance(x, list):
            seen_heads.add(str(x[0]))
        out.append(x)
    for x in parent[2:]:
        if not isinstance(x, list):
            continue
        h = str(x[0])
        if h == "property":
            if str(x[1]) in child_props:
                continue
            out.append(x)
        elif h == "symbol":
            out.append(x)
        elif h not in seen_heads:
            out.append(x)
    return out


def _rename_subsymbols(sym, newbase):
    """Sub-unit symbols are named '<base>_<unit>_<style>'; retarget to newbase."""
    out = []
    for x in sym:
        if isinstance(x, list) and x and str(x[0]) == "symbol" and isinstance(x[1], str):
            m = re.match(r"^(.*)_(\d+)_(\d+)$", str(x[1]))
            if m:
                x = [x[0], "%s_%s_%s" % (newbase, m.group(2), m.group(3))] + list(x[2:])
        out.append(x)
    return out


def _pins_of(sym, unit=1, body_style=1):
    """[(number, name, lib_x, lib_y, angle, etype)] for the given unit."""
    res = []
    for sub in findall(sym, "symbol"):
        m = re.match(r"^(.*)_(\d+)_(\d+)$", str(sub[1]))
        if not m:
            continue
        u, b = int(m.group(2)), int(m.group(3))
        if u not in (0, unit) or b not in (0, body_style):
            continue
        for p in findall(sub, "pin"):
            at = find(p, "at")
            name = find(p, "name")
            number = find(p, "number")
            res.append((
                str(number[1]) if number else "",
                str(name[1]) if name else "",
                float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0,
                str(p[1]),
            ))
    return res


def _unit_count(sym):
    n = 1
    for sub in findall(sym, "symbol"):
        m = re.match(r"^(.*)_(\d+)_(\d+)$", str(sub[1]))
        if m:
            n = max(n, int(m.group(2)))
    return n


# -------------------------------------------------------------- placement math

def transform(dx, dy, rot, mirror):
    """Map a symbol-local offset onto the sheet.

    Library Y is up, sheet Y is down, so the raw offset is (px, -py).
    Mirror is applied in the symbol frame, then rotation (CCW on screen).
    """
    a = math.radians(rot % 360)
    c, s = math.cos(a), math.sin(a)
    x = dx * c + dy * s
    y = -dx * s + dy * c
    # KiCad applies the mirror after the rotation (verified against files
    # written by Eeschema: see gen/check_transform.py).
    if mirror == "x":        # flip about the horizontal axis
        y = -y
    elif mirror == "y":      # flip about the vertical axis
        x = -x
    return _r(x), _r(y)


def _r(v):
    return round(v + 0.0, 4)


def pin_xy(sym, number, at, rot=0, mirror=None, unit=1):
    for num, name, px, py, pang, etype in _pins_of(sym, unit):
        if num == str(number):
            dx, dy = transform(px, -py, rot, mirror)
            return (_r(at[0] + dx), _r(at[1] + dy))
    raise KeyError("pin %r not found (have %s)"
                   % (number, [p[0] for p in _pins_of(sym, unit)]))


# ------------------------------------------------------------------- elements

VALID_JUSTIFY = ("left", "right", "top", "bottom", "mirror")


def _just_tokens(justify):
    """KiCad has no `center` justify token - centred is the absence of one.
    Emitting it aborts the whole file's parse silently, so filter it out."""
    if not justify:
        return []
    toks = [t for t in justify.split() if t in VALID_JUSTIFY]
    bad = [t for t in justify.split() if t not in VALID_JUSTIFY]
    if bad and set(bad) - {"center", "centre", "middle"}:
        raise ValueError("unknown justify token(s): %s" % " ".join(bad))
    return toks


def _effects(size=1.27, justify=None, hide=False, rot_text=None):
    e = [Sym("effects"), [Sym("font"), [Sym("size"), size, size]]]
    toks = _just_tokens(justify)
    if toks:
        e.append([Sym("justify")] + [Sym(j) for j in toks])
    if hide:
        e.append([Sym("hide"), Sym("yes")])
    return e


class Inst:
    """A placed symbol."""

    def __init__(self, sheet, lib_id, ref, value, at, rot, mirror, unit, sym):
        self.sheet = sheet
        self.lib_id = lib_id
        self.ref = ref
        self.value = value
        self.at = at
        self.rot = rot
        self.mirror = mirror
        self.unit = unit
        self.sym = sym

    def pin(self, number):
        return pin_xy(self.sym, number, self.at, self.rot, self.mirror, self.unit)

    def pin_by_name(self, pname):
        for num, name, px, py, pang, etype in _pins_of(self.sym, self.unit):
            if name == pname:
                return self.pin(num)
        raise KeyError("pin named %r not found on %s" % (pname, self.ref))

    def pins(self):
        return {num: self.pin(num) for num, *_ in _pins_of(self.sym, self.unit)}


def _lbl_justify(rot, vertical):
    """KiCad's own convention for label text placement.

    Plain labels are baseline-justified onto the wire so the glyphs sit clear
    of it; flagged labels centre their text inside the flag body.
    """
    h = "right" if int(rot) % 360 in (180, 270) else "left"
    return h + " bottom" if vertical else h


class Sheet:
    def __init__(self, lib, name, paper="A3", title="", rev="", company="",
                 date="", comments=None, uuid_seed=None):
        self.lib = lib
        self.name = name
        self.paper = paper
        self.title = title
        self.rev = rev
        self.company = company
        self.date = date
        self.comments = comments or {}
        self.uuid = uid(uuid_seed or ("sheet:" + name))
        self.items = []          # raw sexp forms, emitted in order
        self.symbols = []        # Inst list
        self.sheets = []         # child sheet dicts
        self._n = 0
        self._lib_ids = []

    # -- helpers ------------------------------------------------------------
    def _uid(self, tag):
        self._n += 1
        return uid("%s/%s/%d" % (self.name, tag, self._n))

    # -- symbols ------------------------------------------------------------
    def symbol(self, lib_id, ref, value=None, at=(0, 0), rot=0, mirror=None,
               unit=1, footprint="", datasheet="", fields=None,
               ref_at=None, val_at=None, hide_ref=False, hide_val=False,
               dnp=False, in_bom=True, on_board=True, ref_justify=None,
               val_justify=None, exclude_from_bom=False, field_size=None):
        sym = self.lib.get(lib_id)
        if lib_id not in self._lib_ids:
            self._lib_ids.append(lib_id)
        if value is None:
            vp = find(sym, "property")
            value = lib_id.split(":", 1)[1]
            for p in findall(sym, "property"):
                if str(p[1]) == "Value":
                    value = str(p[2])
        inst = Inst(self, lib_id, ref, value, (float(at[0]), float(at[1])),
                    rot, mirror, unit, sym)
        self.symbols.append(inst)

        u = self._uid("sym:" + ref)
        form = [Sym("symbol"),
                [Sym("lib_id"), lib_id],
                [Sym("at"), float(at[0]), float(at[1]), int(rot)],
                [Sym("unit"), int(unit)],
                [Sym("body_style"), 1],
                [Sym("exclude_from_sim"), Sym("no")],
                [Sym("in_bom"), Sym("yes" if in_bom and not exclude_from_bom else "no")],
                [Sym("on_board"), Sym("yes" if on_board else "no")],
                [Sym("in_pos_files"), Sym("yes")],
                [Sym("dnp"), Sym("yes" if dnp else "no")],
                [Sym("uuid"), u]]
        if mirror:
            form.insert(3, [Sym("mirror"), Sym(mirror)])

        # KiCad adds the symbol's own rotation to a property's text angle, so
        # a field on a 90/270-rotated part needs 90 here to read horizontally.
        text_rot = 90 if int(rot) % 180 else 0

        def prop(nm, val, pos, hide=False, just=None, rotp=None, size=None):
            a = text_rot if rotp is None else int(rotp)
            p = [Sym("property"), nm, val,
                 [Sym("at"), float(pos[0]), float(pos[1]), a]]
            if hide:
                p.append([Sym("hide"), Sym("yes")])
            p.append([Sym("show_name"), Sym("no")])
            p.append([Sym("do_not_autoplace"), Sym("no")])
            p.append(_effects(size=size or 1.27, justify=just))
            return p

        # "Datasheet" and "Footprint" are built-in properties; take them from
        # `fields` when supplied so callers can pass one part record wholesale
        # without emitting a duplicate property.
        extra = dict(fields or {})
        datasheet = extra.pop("Datasheet", None) or datasheet
        footprint = extra.pop("Footprint", None) or footprint

        rp = ref_at if ref_at else (at[0], at[1] - 5.08)
        vp = val_at if val_at else (at[0], at[1] + 5.08)
        form.append(prop("Reference", ref, rp, hide_ref, ref_justify,
                         size=field_size))
        form.append(prop("Value", value, vp, hide_val, val_justify,
                         size=field_size))
        form.append(prop("Footprint", footprint, at, True))
        form.append(prop("Datasheet", datasheet, at, True))
        for k, v in extra.items():
            form.append(prop(k, v, at, True))

        for num, *_ in _pins_of(sym, unit):
            form.append([Sym("pin"), num, [Sym("uuid"), self._uid("pin:%s:%s" % (ref, num))]])

        form.append([Sym("instances"),
                     [Sym("project"), self.project_name(),
                      [Sym("path"), self.inst_path(),
                       [Sym("reference"), ref],
                       [Sym("unit"), int(unit)]]]])
        self.items.append(form)
        return inst

    # overridden by the Design builder
    def project_name(self):
        return getattr(self, "_project", "project")

    def inst_path(self):
        return getattr(self, "_path", "/" + self.uuid)

    # -- wires / graphics ---------------------------------------------------
    def wire(self, p1, p2):
        self.items.append([Sym("wire"),
                           [Sym("pts"), [Sym("xy"), _r(p1[0]), _r(p1[1])],
                            [Sym("xy"), _r(p2[0]), _r(p2[1])]],
                           [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]],
                           [Sym("uuid"), self._uid("wire")]])

    def poly(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.wire(a, b)

    def bus(self, p1, p2):
        self.items.append([Sym("bus"),
                           [Sym("pts"), [Sym("xy"), _r(p1[0]), _r(p1[1])],
                            [Sym("xy"), _r(p2[0]), _r(p2[1])]],
                           [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]],
                           [Sym("uuid"), self._uid("bus")]])

    def junction(self, p):
        self.items.append([Sym("junction"), [Sym("at"), _r(p[0]), _r(p[1])],
                           [Sym("diameter"), 0],
                           [Sym("color"), 0, 0, 0, 0],
                           [Sym("uuid"), self._uid("junc")]])

    def nc(self, p):
        self.items.append([Sym("no_connect"), [Sym("at"), _r(p[0]), _r(p[1])],
                           [Sym("uuid"), self._uid("nc")]])

    def label(self, text, p, rot=0, justify=None, size=1.27):
        justify = justify or _lbl_justify(rot, True)
        self.items.append([Sym("label"), text,
                           [Sym("at"), _r(p[0]), _r(p[1]), int(rot)],
                           [Sym("fields_autoplaced"), Sym("yes")],
                           _effects(size, justify),
                           [Sym("uuid"), self._uid("lbl")]])

    def glabel(self, text, p, rot=0, shape="bidirectional", justify=None, size=1.27):
        justify = justify or _lbl_justify(rot, False)
        self.items.append([Sym("global_label"), text,
                           [Sym("shape"), Sym(shape)],
                           [Sym("at"), _r(p[0]), _r(p[1]), int(rot)],
                           [Sym("fields_autoplaced"), Sym("yes")],
                           _effects(size, justify),
                           [Sym("uuid"), self._uid("glbl")]])

    def hlabel(self, text, p, rot=0, shape="input", justify=None, size=1.27):
        justify = justify or _lbl_justify(rot, False)
        self.items.append([Sym("hierarchical_label"), text,
                           [Sym("shape"), Sym(shape)],
                           [Sym("at"), _r(p[0]), _r(p[1]), int(rot)],
                           _effects(size, justify),
                           [Sym("uuid"), self._uid("hlbl")]])

    def rect(self, p1, p2, stroke=0.3, color=(0, 0, 0, 0), fill=(0, 0, 0, 0),
             stroke_type="solid"):
        self.items.append([Sym("rectangle"),
                           [Sym("start"), _r(p1[0]), _r(p1[1])],
                           [Sym("end"), _r(p2[0]), _r(p2[1])],
                           [Sym("stroke"), [Sym("width"), stroke],
                            [Sym("type"), Sym(stroke_type)],
                            [Sym("color")] + list(color)],
                           [Sym("fill"), [Sym("type"), Sym("color")],
                            [Sym("color")] + list(fill)],
                           [Sym("uuid"), self._uid("rect")]])

    def text(self, s, p, size=1.27, rot=0, justify="left", bold=False, color=None):
        eff = [Sym("effects"), [Sym("font"), [Sym("size"), size, size]]]
        if bold:
            eff[1].append([Sym("bold"), Sym("yes")])
        if color:
            eff[1].append([Sym("color")] + list(color))
        toks = _just_tokens(justify)
        if toks:
            eff.append([Sym("justify")] + [Sym(j) for j in toks])
        self.items.append([Sym("text"), s,
                           [Sym("exclude_from_sim"), Sym("no")],
                           [Sym("at"), _r(p[0]), _r(p[1]), int(rot)],
                           eff,
                           [Sym("uuid"), self._uid("txt")]])

    def line(self, p1, p2, stroke=0.15, color=(0, 0, 0, 0), stroke_type="dash"):
        self.items.append([Sym("polyline"),
                           [Sym("pts"), [Sym("xy"), _r(p1[0]), _r(p1[1])],
                            [Sym("xy"), _r(p2[0]), _r(p2[1])]],
                           [Sym("stroke"), [Sym("width"), stroke],
                            [Sym("type"), Sym(stroke_type)],
                            [Sym("color")] + list(color)],
                           [Sym("uuid"), self._uid("poly")]])

    # -- hierarchy ----------------------------------------------------------
    def sheet_symbol(self, name, filename, at, size, pins=None, page="2"):
        u = uid("sheetsym:%s" % filename)
        form = [Sym("sheet"),
                [Sym("at"), float(at[0]), float(at[1])],
                [Sym("size"), float(size[0]), float(size[1])],
                [Sym("exclude_from_sim"), Sym("no")],
                [Sym("in_bom"), Sym("yes")],
                [Sym("on_board"), Sym("yes")],
                [Sym("dnp"), Sym("no")],
                [Sym("stroke"), [Sym("width"), 0.1524], [Sym("type"), Sym("solid")]],
                [Sym("fill"), [Sym("color"), 0, 0, 0, 0]],
                [Sym("uuid"), u],
                [Sym("property"), "Sheetname", name,
                 [Sym("at"), float(at[0]), float(at[1]) - 0.7116, 0],
                 [Sym("show_name"), Sym("no")], [Sym("do_not_autoplace"), Sym("no")],
                 _effects(1.27, "left bottom")],
                [Sym("property"), "Sheetfile", filename,
                 [Sym("at"), float(at[0]), float(at[1]) + float(size[1]) + 0.5846, 0],
                 [Sym("show_name"), Sym("no")], [Sym("do_not_autoplace"), Sym("no")],
                 _effects(1.27, "left top")]]
        for (pname, ptype, px, py, prot, pjust) in (pins or []):
            form.append([Sym("pin"), pname, Sym(ptype),
                         [Sym("at"), _r(px), _r(py), int(prot)],
                         _effects(1.27, pjust),
                         [Sym("uuid"), uid("sheetpin:%s:%s" % (filename, pname))]])
        form.append([Sym("instances"),
                     [Sym("project"), "",
                      [Sym("path"), "/" + self.uuid, [Sym("page"), str(page)]]]])
        self.items.append(form)
        return u

    # -- output -------------------------------------------------------------
    def to_sexp(self):
        libsyms = [Sym("lib_symbols")]
        for lid in sorted(set(self._lib_ids)):
            libsyms.append(self.lib.embed(lid))
        tb = [Sym("title_block")]
        if self.title:
            tb.append([Sym("title"), self.title])
        if self.date:
            tb.append([Sym("date"), self.date])
        if self.rev:
            tb.append([Sym("rev"), self.rev])
        if self.company:
            tb.append([Sym("company"), self.company])
        for k in sorted(self.comments):
            tb.append([Sym("comment"), int(k), self.comments[k]])

        out = [Sym("kicad_sch"),
               [Sym("version"), SCH_VERSION],
               [Sym("generator"), "eeschema"],
               [Sym("generator_version"), "10.0"],
               [Sym("uuid"), self.uuid],
               [Sym("paper"), self.paper]]
        if len(tb) > 1:
            out.append(tb)
        out.append(libsyms)
        out.extend(self.items)
        out.append([Sym("embedded_fonts"), Sym("no")])
        return out

    def write(self, path):
        txt = dump(self.to_sexp()) + "\n"
        with open(path, "w") as f:
            f.write(txt)
        return path
