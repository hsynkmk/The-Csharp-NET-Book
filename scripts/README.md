# scripts/

Maintenance scripts for the book. Run with `python -I scripts/<name>.py` from the repository root.

| Script | Purpose |
|---|---|
| `check_links.py` | Verifies every relative markdown link and `#anchor` in the book. Run before every commit; it must report **0 broken**. |
| `merge_drills.py` | Merges two `Questions.md`/`Coding.md` drill files (append, renumber, drop duplicates). |
| `restructure.py` | **Historical, one-shot.** Interleaved the former `DotNetBook/` into this book (November 2026) and rewrote all links. It expects the old `DotNetBook/` folder and won't run again; kept for traceability. |
| `fix_labels.py` | **Historical, one-shot.** Rewrote stale chapter/file link labels and plain-text references after the restructure, using `mapping.tsv`. |
| `mapping.tsv` | Old path → new path for every file of both original books (useful when following old links or bookmarks). |
