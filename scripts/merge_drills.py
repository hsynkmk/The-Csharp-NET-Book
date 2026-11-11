"""Merge two Questions.md / Coding.md drill files.

Usage:
  python -I scripts/merge_drills.py BASE OTHER "Section title" [--drop 3,8] [--kind q|c]

Appends the items of OTHER (questions `### Qn.` or problems `## Problem n` /
`### Problem n`) to BASE under `## <Section title>`, renumbering them to
continue BASE's numbering and using BASE's heading style. Items listed in
--drop (OTHER's original numbers) are skipped as duplicates. BASE's footer
(text after the final `---` that follows the last item) is kept at the end.
OTHER is deleted with `git rm` afterwards.
"""
from __future__ import annotations

import argparse
import re
import subprocess

Q_RE = re.compile(r"^(#{2,3}) Q(\d+)\.\s*(.*)$")
P_RE = re.compile(r"^(#{2,3}) Problem (\d+)(?:\s*[:—–.-]\s*(.*))?\s*$")


def split_items(text: str, rx: re.Pattern[str]):
    lines = text.split("\n")
    idx = [i for i, l in enumerate(lines) if rx.match(l.rstrip("\r"))]
    if not idx:
        raise SystemExit("no items found")
    head = "\n".join(lines[: idx[0]])
    items = []
    for k, start in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        items.append(lines[start:end])
    # footer: trailing lines of the last item after its last '---' separator line
    last = items[-1]
    seps = [i for i, l in enumerate(last) if l.strip() == "---"]
    footer: list[str] = []
    if seps:
        footer = last[seps[-1]:]
        items[-1] = last[: seps[-1]]
    return head, items, footer


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("other")
    ap.add_argument("section")
    ap.add_argument("--drop", default="")
    ap.add_argument("--kind", choices=["q", "c"], default="q")
    a = ap.parse_args()
    rx = Q_RE if a.kind == "q" else P_RE
    drop = {int(x) for x in a.drop.split(",") if x.strip()}

    base = open(a.base, encoding="utf-8", newline="").read()
    other = open(a.other, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in base else "\n"
    base = base.replace("\r\n", "\n")
    other = other.replace("\r\n", "\n")

    bhead, bitems, bfooter = split_items(base, rx)
    _, oitems, _ = split_items(other, rx)
    level = rx.match(bitems[0][0]).group(1)
    n = len(bitems)
    out = [bhead.rstrip("\n"), ""]
    for it in bitems:
        out.extend(it)
    if out[-1].strip() != "---":
        out += ["---", ""]
    out += [f"## {a.section}", "", "---", ""]
    kept = 0
    for it in oitems:
        m = rx.match(it[0])
        if int(m.group(2)) in drop:
            continue
        n += 1
        kept += 1
        title = (m.group(3) or "").strip()
        it = list(it)
        it[0] = f"{level} Q{n}. {title}" if a.kind == "q" else (f"{level} Problem {n}: {title}" if title else f"{level} Problem {n}")
        while it and it[-1].strip() in ("", "---"):
            it.pop()
        out.extend(it)
        out += ["", "---", ""]
    if bfooter:
        while out and out[-1].strip() in ("", "---"):
            out.pop()
        out += [""] + bfooter
    text = "\n".join(out).rstrip("\n") + "\n"
    open(a.base, "w", encoding="utf-8", newline="").write(text.replace("\n", nl))
    subprocess.run(["git", "rm", "-q", "-f", a.other], check=True)
    print(f"{a.base}: {len(bitems)} + {kept} items (dropped {len(drop)})")


if __name__ == "__main__":
    main()
