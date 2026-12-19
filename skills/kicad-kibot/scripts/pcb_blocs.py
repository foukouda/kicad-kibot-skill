#!/usr/bin/env python3
"""Compare two .kicad_pcb files block by block, or paste only the wanted changes into the original text.

Usage
  python -I pcb_blocs.py diff BEFORE.kicad_pcb AFTER.kicad_pcb
  python -I pcb_blocs.py coller ORIGINAL.kicad_pcb MODIFIED.kicad_pcb OUT.kicad_pcb --couches F.SilkS [--pieces L1,C31]

A board saved by KiCad's Python differs from the original in places nobody touched. "coller" keeps the original text,
its line endings included, and takes from MODIFIED only the drawings on the given layers, the groups that hold them
and the footprints named with --pieces. Every other difference is listed and left out. OUT may not be ORIGINAL.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path


def read(path):
    raw = Path(path).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def blocks(text):
    """(start, end) of every block directly inside the (kicad_pcb ...) block."""
    out, depth, start, quoted = [], 0, 0, False
    for m in re.finditer(r'\\.|["()]', text):
        c = m[0]
        if c == '"':
            quoted = not quoted
        elif quoted or c[0] == "\\":
            continue
        elif c == "(":
            if depth == 1:
                start = m.start()
            depth += 1
        else:
            depth -= 1
            if depth == 1:
                out.append((start, m.end()))
    if depth or quoted:
        sys.exit("unbalanced file: not a complete board")
    return out


def kind(b):
    return re.match(r"\((\w+)", b)[1]


def layer(b):
    m = re.search(r"\(layers? ([^()]*)\)", b)
    return " ".join(re.findall(r'"([^"]+)"', m[1])) if m else ""


def reference(b):
    m = re.search(r'\(property "Reference" "([^"]*)"', b)
    return m[1] if m else ""


def name(b):
    net = re.search(r'\n\t\t\(net (?:\d+ )?"([^"]*)"', b)
    group = re.match(r'\(group "([^"]*)"', b)
    where = "" if kind(b) == "group" else layer(b)
    return " ".join(x for x in (kind(b), reference(b), group and group[1], where, net and net[1]) if x)


def load(path):
    """Text, line ending, and {key: (start, end)}. The key is the uuid, or the first line for setup, layers..."""
    text, nl = read(path)
    table, seen = {}, Counter()
    for i, j in blocks(text):
        m = re.search(r'\n\t\t\(uuid "([^"]+)"', text[i:j])
        key = m[1] if m else text[i:j].split("\n")[0]
        seen[key] += 1
        table[(key, seen[key])] = (i, j)
    return text, nl, table


def report(title, items):
    print(f"{title}: {len(items)}")
    for n, c in sorted(Counter(items).items()):
        print(f"   {c:>4} x {n}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("diff")
    p.add_argument("a")
    p.add_argument("b")
    p = sub.add_parser("coller")
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("out")
    p.add_argument("--couches", default="", help="layers of the drawings to take, comma separated")
    p.add_argument("--pieces", default="", help="references of the footprints to take, comma separated")
    o = ap.parse_args()
    a, nl, ka = load(o.a)
    b, _, kb = load(o.b)
    A = {k: a[i:j] for k, (i, j) in ka.items()}
    B = {k: b[i:j] for k, (i, j) in kb.items()}
    gone = [k for k in A if k not in B]
    new = [k for k in B if k not in A]
    mod = [k for k in A if k in B and A[k] != B[k]]
    if o.cmd == "diff":
        report("removed", [name(A[k]) for k in gone])
        report("added", [name(B[k]) for k in new])
        report("changed", [name(B[k]) for k in mod])
        return
    if Path(o.out).resolve() == Path(o.a).resolve():
        sys.exit("OUT is the original: write next to it, check, then copy")
    layers, refs = set(filter(None, o.couches.split(","))), set(filter(None, o.pieces.split(",")))
    if not layers and not refs:
        ap.error("give --couches or --pieces")

    def drawing(t):
        return kind(t).startswith("gr_") and layer(t) in layers

    moved = {k[0] for k in gone if drawing(A[k])} | {k[0] for k in new if drawing(B[k])}

    def wanted(t):
        if kind(t) == "footprint":
            return reference(t) in refs
        if kind(t) == "group":
            return any(u in moved for u in re.findall(r'"([0-9a-f-]{36})"', t))
        return drawing(t)

    g, n, m = [k for k in gone if wanted(A[k])], [k for k in new if wanted(B[k])], [k for k in mod if wanted(B[k])]
    left = [name(A[k]) for k in gone if k not in g] + [name(B[k]) for k in new + mod if k not in n and k not in m]
    edits = [(*ka[k], B[k]) for k in m]
    for k in g:
        i, j = ka[k]
        while a[i - 1] == "\t":
            i -= 1
        edits.append((i - (a[i - 1] == "\n"), j, ""))
    if n:
        end = max((ka[k][1] for k in A if kind(A[k]).startswith("gr_") or kind(A[k]) == "footprint"), default=None)
        if end is None:
            sys.exit("no drawing and no footprint in the original: nowhere to paste")
        edits.append((end, end, "".join("\n\t" + B[k] for k in n)))
    for i, j, t in sorted(edits, key=lambda e: e[:2], reverse=True):
        a = a[:i] + t + a[j:]
    blocks(a)
    Path(o.out).write_bytes(a.replace("\n", nl).encode("utf-8"))
    report("removed", [name(A[k]) for k in g])
    report("added", [name(B[k]) for k in n])
    report("changed", [name(B[k]) for k in m])
    report("left out (not asked)", left)


if __name__ == "__main__":
    main()
