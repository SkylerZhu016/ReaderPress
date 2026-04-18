#!/usr/bin/env python3
"""
sync_chapters.py — Chapter synchronization module for the SYNC stage.

Manages the DOCX source → MD → docs/chapters/ pipeline with
HTML-safe overwrite protection.

Modes:
  --diff    Compare DOCX sources against docs/chapters/ MD files
  --copy    Copy output/*.md to docs/chapters/ with safety checks
  --report  Print per-chapter status summary (default)

Usage:
  python sync_chapters.py --report
  python sync_chapters.py --diff
  python sync_chapters.py --copy
  python sync_chapters.py --copy --force
  python sync_chapters.py --copy --dry-run
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple

# ---------------------------------------------------------------------------
# Default paths (relative to this script's directory)
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent

DEFAULT_SOURCE_DOCX_DIR = Path(
    r"C:\path\to\your\docx\source\chapters"
)
DEFAULT_MD_DIR = SCRIPT_DIR / "output" / "chapters"
DEFAULT_EN_MD_DIR = SCRIPT_DIR / "output" / "en" / "chapters"
DEFAULT_DOCS_DIR = SCRIPT_DIR.parent / "docs"


# ---------------------------------------------------------------------------
# HTML detection
# ---------------------------------------------------------------------------

# Patterns (anchored at start of tag — case-insensitive on tag name)
_HTML_PATTERNS = [
    re.compile(r"<\s*span\s+style\s*=", re.IGNORECASE),
    re.compile(r"<\s*div\s+style\s*=", re.IGNORECASE),
    re.compile(r"<\s*ChapterStatus\b", re.IGNORECASE),
    re.compile(r"<\s*p\s+style\s*=", re.IGNORECASE),
    re.compile(r"<\s*table\b", re.IGNORECASE),
    re.compile(r"<\s*blockquote\s+style\s*=", re.IGNORECASE),
]


def file_contains_custom_html(path: Path) -> bool:
    """Return True if *path* contains any custom HTML patterns."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return any(pat.search(text) for pat in _HTML_PATTERNS)


# ---------------------------------------------------------------------------
# Natural sort key for chapter files
# ---------------------------------------------------------------------------

_CHAPTER_RE = re.compile(r"chapter-(\d+)", re.IGNORECASE)


def _chapter_number(name: str) -> int:
    m = _CHAPTER_RE.search(name)
    return int(m.group(1)) if m else 2**30


def sorted_chapter_files(files: list[Path]) -> list[Path]:
    """Sort chapter files numerically: chapter-0, chapter-1, …, chapter-10."""
    return sorted(files, key=lambda p: _chapter_number(p.name))


# ---------------------------------------------------------------------------
# DOCX source helpers
# ---------------------------------------------------------------------------

_DOCX_NUM_RE = re.compile(r"^(\d+)\.")


def _extract_chapter_num(docx_path: Path) -> Optional[int]:
    """Extract chapter number from a DOCX filename like '3. 第三章 ....docx'."""
    m = _DOCX_NUM_RE.match(docx_path.name)
    return int(m.group(1)) if m else None


def _find_docx_files(docx_dir: Path) -> dict[int, Path]:
    """Return {chapter_num: docx_path} mapping for all .docx files."""
    result: dict[int, Path] = {}
    if not docx_dir.is_dir():
        print(f"WARNING: DOCX source directory not found: {docx_dir}")
        return result
    for entry in sorted(docx_dir.iterdir()):
        if not entry.is_file() or entry.suffix.lower() != ".docx":
            continue
        n = _extract_chapter_num(entry)
        if n is not None:
            result[n] = entry
    return result


# ---------------------------------------------------------------------------
# Status helpers
# ---------------------------------------------------------------------------

def _get_md_status(docx_mtime: Optional[float], md_path: Path) -> str:
    """Determine sync status for a single chapter."""
    if not md_path.is_file():
        return "no MD exists"

    if file_contains_custom_html(md_path):
        return "has custom HTML"

    if docx_mtime is None:
        return "up to date"

    md_mtime = md_path.stat().st_mtime
    if md_mtime >= docx_mtime:
        return "up to date"
    return "needs update"


# ---------------------------------------------------------------------------
# DIFF mode
# ---------------------------------------------------------------------------

def _fmt_time(ts: Optional[float]) -> str:
    if ts is None:
        return "N/A"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def run_diff(
    docx_dir: Path,
    docs_chapters_dir: Path,
) -> None:
    """Compare DOCX sources against docs/chapters/ MD files."""
    docx_map = _find_docx_files(docx_dir)
    if not docx_map:
        print("No DOCX source files found.")
        return

    # Determine all chapter numbers present (DOCX + MD files)
    all_nums = set(docx_map.keys())
    if docs_chapters_dir.is_dir():
        for entry in docs_chapters_dir.iterdir():
            m = _CHAPTER_RE.match(entry.name) if entry.suffix == ".md" else None
            if m:
                all_nums.add(int(m.group(1)))

    rows: list[Tuple[int, str, str, str, str, str]] = []
    for n in sorted(all_nums):
        docx_path = docx_map.get(n)
        md_path = docs_chapters_dir / f"chapter-{n}.md"

        docx_label = docx_path.name if docx_path else "(missing)"
        docx_mtime = docx_path.stat().st_mtime if docx_path else None
        md_mtime = md_path.stat().st_mtime if md_path.is_file() else None
        status = _get_md_status(docx_mtime, md_path)

        rows.append((
            n,
            docx_label,
            _fmt_time(docx_mtime),
            _fmt_time(md_mtime),
            status,
            "(protected)" if status == "has custom HTML" else "",
        ))

    # Print table
    header = f"{'Ch':>3}  {'DOCX Source':<45}  {'DOCX modified':<20}  {'MD modified':<20}  {'Status':<20}  Notes"
    print(header)
    print("-" * len(header))
    for n, docx_label, docx_ts, md_ts, status, notes in rows:
        print(
            f"{n:>3}  {docx_label:<45}  {docx_ts:<20}  {md_ts:<20}  {status:<20}  {notes}"
        )

    # Summary
    total = len(rows)
    up_to_date = sum(1 for r in rows if r[4] == "up to date")
    needs_update = sum(1 for r in rows if r[4] == "needs update")
    no_md = sum(1 for r in rows if r[4] == "no MD exists")
    html_prot = sum(1 for r in rows if r[4] == "has custom HTML")
    print(f"\nSummary: {total} chapters — {up_to_date} up to date, "
          f"{needs_update} need update, {no_md} no MD, {html_prot} protected (custom HTML)")


# ---------------------------------------------------------------------------
# COPY mode
# ---------------------------------------------------------------------------

def _confirm_overwrite() -> bool:
    """Ask user for confirmation to overwrite HTML-protected files."""
    try:
        answer = input("Overwrite HTML-protected files? [y/N]: ").strip().lower()
        return answer in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False


def _safe_copy(
    src: Path,
    dst: Path,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> Tuple[str, Path]:
    """
    Copy *src* → *dst* with HTML-safety check.

    Returns (action, actual_dst_path).  action is one of:
      'copied' | 'skipped-html' | 'drafted' | 'forced' | 'unchanged'
    """
    # Nothing to copy
    if not src.is_file():
        return ("no-source", dst)

    # If target exists and has the same content, skip
    if dst.is_file():
        src_content = src.read_bytes()
        dst_content = dst.read_bytes()
        if src_content == dst_content:
            return ("unchanged", dst)

    has_html = dst.is_file() and file_contains_custom_html(dst)

    if has_html:
        if not force:
            draft_path = dst.with_name(dst.stem + ".draft.md")
            if not dry_run:
                print(
                    f"WARNING: {dst.name} contains custom HTML styles — "
                    f"saving as {draft_path.name}"
                )
                _write_copy(src, draft_path)
            return ("drafted", draft_path)
        else:
            if not _confirm_overwrite():
                print(f"Skipped (user declined): {dst.name}")
                return ("skipped-html", dst)

    # Perform the copy
    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        _write_copy(src, dst)

    action = "forced" if (has_html and force) else "copied"
    return (action, dst)


def _write_copy(src: Path, dst: Path) -> None:
    """Copy file content (shutil for permissions + content)."""
    shutil.copy2(src, dst)


def _collect_md_files(md_dir: Path) -> list[Path]:
    """Return sorted list of chapter-*.md files in *md_dir*."""
    if not md_dir.is_dir():
        return []
    files = [p for p in md_dir.iterdir() if p.is_file() and p.suffix == ".md" and _CHAPTER_RE.match(p.name)]
    return sorted_chapter_files(files)


def run_copy(
    md_dir: Path,
    en_md_dir: Path,
    docs_dir: Path,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> None:
    """Copy output MD files to docs/chapters/ and docs/en/chapters/."""
    targets = [
        (md_dir, docs_dir / "chapters", "CN"),
        (en_md_dir, docs_dir / "en" / "chapters", "EN"),
    ]

    stats = {"copied": 0, "skipped-html": 0, "drafted": 0, "forced": 0, "unchanged": 0, "no-source": 0}

    for src_dir, dst_dir, label in targets:
        print(f"\n[{label}] Syncing {src_dir} → {dst_dir}")
        md_files = _collect_md_files(src_dir)
        if not md_files:
            print(f"  No chapter-*.md files found in {src_dir}")
            continue

        for src in md_files:
            dst = dst_dir / src.name
            action, actual_dst = _safe_copy(src, dst, force=force, dry_run=dry_run)
            stats[action] += 1

            prefix = "[DRY-RUN] " if dry_run else ""
            if action == "copied":
                print(f"  {prefix}Copied: {src.name}")
            elif action == "forced":
                print(f"  {prefix}FORCED overwrite (HTML): {src.name}")
            elif action == "drafted":
                print(f"  {prefix}Drafted: {src.name} → {actual_dst.name}")
            elif action == "skipped-html":
                print(f"  {prefix}Skipped (HTML protected): {src.name}")
            elif action == "unchanged":
                print(f"  {prefix}Unchanged: {src.name}")
            elif action == "no-source":
                print(f"  {prefix}No source: {src.name}")

    print()
    print(f"=== Copy Summary ===")
    print(f"  Copied:             {stats['copied']}")
    print(f"  Skipped (HTML):     {stats['skipped-html']}")
    print(f"  Drafts:             {stats['drafted']}")
    print(f"  Forced overwrites:  {stats['forced']}")
    print(f"  Unchanged:          {stats['unchanged']}")
    if dry_run:
        print("  (DRY-RUN: no files were modified)")


# ---------------------------------------------------------------------------
# REPORT mode (default)
# ---------------------------------------------------------------------------

def run_report(
    docx_dir: Path,
    docs_chapters_dir: Path,
) -> None:
    """Print a summary of all chapters and their sync status."""
    docx_map = _find_docx_files(docx_dir)

    all_nums = set(docx_map.keys())
    if docs_chapters_dir.is_dir():
        for entry in docs_chapters_dir.iterdir():
            n = _CHAPTER_RE.match(entry.name)
            if n:
                all_nums.add(int(n.group(1)))

    statuses: dict[str, int] = {
        "up to date": 0,
        "needs update": 0,
        "no MD exists": 0,
        "has custom HTML": 0,
    }

    for n in sorted(all_nums):
        docx_path = docx_map.get(n)
        md_path = docs_chapters_dir / f"chapter-{n}.md"
        docx_mtime = docx_path.stat().st_mtime if docx_path else None
        status = _get_md_status(docx_mtime, md_path)
        statuses[status] += 1

    total = sum(statuses.values())
    print(f"DOCX source:  {docx_dir}")
    print(f"MD target:    {docs_chapters_dir}")
    print()
    print(f"Total chapters: {total}")
    print(f"  Up to date:     {statuses['up to date']}")
    print(f"  Needs update:   {statuses['needs update']}")
    print(f"  No MD exists:   {statuses['no MD exists']}")
    print(f"  Custom HTML:    {statuses['has custom HTML']} (protected)")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Chapter sync — DOCX source → MD → docs/chapters/ pipeline",
    )
    parser.add_argument(
        "--source-docx-dir",
        type=Path,
        default=DEFAULT_SOURCE_DOCX_DIR,
        help="Directory containing source .docx files",
    )
    parser.add_argument(
        "--md-dir",
        type=Path,
        default=DEFAULT_MD_DIR,
        help="Directory containing output Chinese .md chapters",
    )
    parser.add_argument(
        "--en-md-dir",
        type=Path,
        default=DEFAULT_EN_MD_DIR,
        help="Directory containing output English .md chapters",
    )
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=DEFAULT_DOCS_DIR,
        help="VitePress docs root directory",
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--diff",
        action="store_true",
        help="Show differences between DOCX sources and existing MD files",
    )
    mode.add_argument(
        "--copy",
        action="store_true",
        help="Copy chapters from output/ to docs/ with HTML safety checks",
    )
    mode.add_argument(
        "--report",
        action="store_true",
        help="Print chapter status summary (default if no mode given)",
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite HTML-protected files after confirmation prompt",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would happen without modifying files",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    docs_chapters_dir = args.docs_dir / "chapters"

    if args.diff:
        run_diff(args.source_docx_dir, docs_chapters_dir)
    elif args.copy:
        run_copy(
            args.md_dir,
            args.en_md_dir,
            args.docs_dir,
            force=args.force,
            dry_run=args.dry_run,
        )
    else:
        # Default: report
        run_report(args.source_docx_dir, docs_chapters_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())
