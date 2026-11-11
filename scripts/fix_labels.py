"""Rewrite stale chapter/file references after the restructure.

Usage:  python -I scripts/fix_labels.py [--dry-run]

1. Link labels are recomputed from the link TARGET:
   [Ch03 §07](../17-HostingDIConfig/07-IConfiguration.md) -> [Chapter 17 §07](...)
   [05-Options.md](11-Options.md)                         -> [11-Options.md](11-Options.md)
   [`../14-Blazor/`](../27-Blazor/README.md)              -> [`27-Blazor`](../27-Blazor/README.md)
2. Plain-text references ("CSharpBook Chapter 13 §03", "Ch01 §02" in a file that came
   from DotNetBook) are translated through scripts/mapping.tsv using the numbering of
   the book the file originally came from.
Code blocks and inline code are left alone.
"""
from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRY = "--dry-run" in sys.argv

mapping: dict[str, str] = {}      # old -> new
origin: dict[str, str] = {}       # new -> old
with open(os.path.join(ROOT, "scripts", "mapping.tsv"), encoding="utf-8") as fh:
    for line in fh:
        old, new = line.rstrip("\n").split("\t")
        mapping[old] = new
        origin.setdefault(new.split("__MERGE-")[0] + (".md" if "__MERGE-" in new else ""), old)


def link_target(new: str) -> str:
    if "__MERGE-" not in new:
        return new
    d, fn = os.path.split(new)
    if fn.startswith("_"):
        return f"{d}/README.md"
    return f"{d}/{fn.split('__MERGE-')[0]}.md"


# old chapter dir (per book) -> list of old file paths
old_files: dict[str, list[str]] = {}
for old in mapping:
    parts = old.split("/")
    if parts[0] == "DotNetBook" and len(parts) >= 3:
        old_files.setdefault("DotNetBook/" + parts[1], []).append(old)
    elif len(parts) >= 2 and re.match(r"\d\d-", parts[0]):
        old_files.setdefault(parts[0], []).append(old)


def chapter_dirs(book: str) -> dict[int, str]:
    out = {}
    for d in old_files:
        name = d.split("/")[-1]
        if (book == "dnb") == d.startswith("DotNetBook/"):
            out[int(name[:2])] = d
    return out


DIRS = {"root": chapter_dirs("root"), "dnb": chapter_dirs("dnb")}


def translate(book: str, ch: int, sec: str | None) -> tuple[str, str | None] | None:
    """Old (chapter, §file) in `book` numbering -> new (chapter, §file)."""
    d = DIRS[book].get(ch)
    if d is None:
        return None
    if sec:
        for old in old_files[d]:
            if os.path.basename(old).startswith(sec + "-"):
                new = link_target(mapping[old])
                nch = new.split("/")[0][:2]
                fn = os.path.basename(new)
                return nch, (fn[:2] if re.match(r"\d\d", fn) else None)
    readme = d + "/README.md"
    new = link_target(mapping.get(readme, readme))
    return new.split("/")[0][:2], None


LINK_RE = re.compile(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]+)\)")
CH_RE = re.compile(r"(?:(?:CSharpBook|DotNetBook)(?:'s)?\s+)?\b(Chapter|Ch\.?)\s?(\d{1,2})\b(?:\s?§\s?(\d{1,2}))?")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
CODE_SPAN = re.compile(r"`[^`\n]*`")


def target_info(file_new: str, href: str):
    path = href.split("#")[0]
    if not path or re.match(r"^[a-z]+:", path):
        return None
    full = os.path.normpath(os.path.join(os.path.dirname(file_new), path)).replace("\\", "/")
    if full.endswith("/") or not full.endswith(".md"):
        full = full.rstrip("/") + "/README.md"
    parts = full.split("/")
    if len(parts) < 2 or not re.match(r"\d\d-", parts[0]):
        return None
    return parts[0], parts[-1]


def fix_label(label: str, file_new: str, href: str) -> str:
    info = target_info(file_new, href)
    if not info:
        return label
    folder, fn = info
    tick = label.startswith("`") and label.endswith("`")
    core = label.strip("`")
    # (a) folder-ish label
    if re.fullmatch(r"(?:\.\./)?\d\d-[\w.&-]+/?", core) and fn == "README.md":
        new = folder
        return f"`{new}`" if tick else new
    # (b) file-name label
    if re.fullmatch(r"\d\d[a-z]?-[\w.&-]+\.md", core) and fn != "README.md":
        return f"`{fn}`" if tick else fn
    # (d) bare study number
    if folder == "37-Study" and re.fullmatch(r"\d\d[a-z]?", core) and fn != "README.md":
        return fn.split("-")[0]
    # (c) chapter references
    def ch(m: re.Match[str]) -> str:
        word = "Chapter" if m.group(1) == "Chapter" else "Ch"
        sep = " " if word == "Chapter" or re.search(r"\bCh\.?\s\d", m.group(0)) else ""
        out = f"{word}{sep}{folder[:2]}"
        if m.group(3) or fn != "README.md":
            if fn != "README.md" and re.match(r"\d\d", fn):
                out += f" §{fn[:2]}"
        return out
    return CH_RE.sub(ch, label)


def fix_plain(text: str, book: str) -> str:
    def rep(m: re.Match[str]) -> str:
        whole = m.group(0)
        src = book
        if whole.startswith("CSharpBook"):
            src = "root"
        elif whole.startswith("DotNetBook"):
            src = "dnb"
        r = translate(src, int(m.group(2)), m.group(3).zfill(2) if m.group(3) else None)
        if not r:
            return whole
        nch, nsec = r
        word = "Chapter" if m.group(1) == "Chapter" else "Ch"
        sep = " " if word == "Chapter" or re.search(r"Ch\.?\s", whole) else ""
        out = f"{word}{sep}{nch}"
        if m.group(3) and nsec:
            out += f" §{nsec}"
        return out
    return CH_RE.sub(rep, text)


# Lines that existed in the original books (restructure commit, before any content edits),
# keyed to the book they came from. Plain-text references are translated ONLY on these lines;
# anything written after the merge already uses the new numbering.
import subprocess
ORIGINAL_LINES: dict[str, str] = {}
_files = subprocess.run(["git", "ls-tree", "-r", "--name-only", "1bc029b"], cwd=ROOT,
                        capture_output=True, text=True, check=True).stdout.splitlines()
_new2old = {n: o for o, n in mapping.items()}
for f in _files:
    if not f.endswith(".md"):
        continue
    o = _new2old.get(f, f)
    bk = "dnb" if o.startswith("DotNetBook/") else "root"
    blob = subprocess.run(["git", "show", f"1bc029b:{f}"], cwd=ROOT, capture_output=True,
                          check=True).stdout.decode("utf-8", "replace")
    for ln in blob.splitlines():
        if ln.strip():
            ORIGINAL_LINES.setdefault(ln, bk)


def process(file_new: str) -> tuple[str, int]:
    path = os.path.join(ROOT, file_new)
    text = open(path, encoding="utf-8", newline="").read()
    out, changes, in_fence = [], 0, False
    for line in text.split("\n"):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        book = ORIGINAL_LINES.get(line.rstrip(chr(13)))   # None => written after the merge: no plain-text translation
        # protect code spans that are NOT link labels by splitting around links first
        pieces, last = [], 0
        for m in LINK_RE.finditer(line):
            pieces.append(("text", line[last:m.start()]))
            pieces.append(("link", m))
            last = m.end()
        pieces.append(("text", line[last:]))
        new_line = ""
        for kind, val in pieces:
            if kind == "link":
                label, href = val.group(1), val.group(2)
                nl = fix_label(label, file_new, href)
                new_line += f"[{nl}]({href})"
            else:
                segs, l2 = [], 0
                fp = (lambda t: fix_plain(t, book)) if book else (lambda t: t)
                for cm in CODE_SPAN.finditer(val):
                    segs.append(fp(val[l2:cm.start()]))
                    segs.append(cm.group(0))
                    l2 = cm.end()
                segs.append(fp(val[l2:]))
                new_line += "".join(segs)
        if new_line != line:
            changes += 1
        out.append(new_line)
    new_text = "\n".join(out)
    if new_text != text and not DRY:
        open(path, "w", encoding="utf-8", newline="").write(new_text)
    return new_text, changes


def main() -> None:
    total = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in {".git", "scripts"}]
        for fn in filenames:
            if fn.endswith(".md"):
                rel = os.path.relpath(os.path.join(dirpath, fn), ROOT).replace("\\", "/")
                _, c = process(rel)
                total += c
    print(f"{'would change' if DRY else 'changed'} {total} lines")


if __name__ == "__main__":
    main()
