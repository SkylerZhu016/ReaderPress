"""
DOCX to Markdown Converter

Converts .docx novel chapters to VitePress-compatible .md files.
Merges features from old `convert_docx_to_md.py` and `batch_convert.py` (now deleted).

Usage:
    python docx_to_md.py [--source-dir PATH] [--output-dir PATH] [--chapter N] [--dry-run]
"""

import argparse
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH


# =============================================================================
# Core Conversion Functions
# =============================================================================


def runs_to_markdown(paragraph):
    """Convert Word runs with bold/italic to Markdown formatting.

    Adjacent runs sharing identical bold/italic state are merged into a single
    text span so the output is clean (no redundant marker pairs).

    Returns:
        str: Paragraph text with **bold** and *italic* markers.
    """
    if not paragraph.runs:
        return ""

    tokens: list[tuple[str, bool, bool]] = []
    for run in paragraph.runs:
        text = run.text
        if not text:
            continue
        is_bold = bool(run.bold)
        is_italic = bool(run.italic)
        tokens.append((text, is_bold, is_italic))

    if not tokens:
        return ""

    # Merge adjacent tokens with the same (bold, italic) state
    merged: list[list[str, bool, bool]] = []  # [combined_text, bold, italic]
    for text, bold, italic in tokens:
        if merged and merged[-1][1] == bold and merged[-1][2] == italic:
            merged[-1][0] += text
        else:
            merged.append([text, bold, italic])

    # Build markdown with wrappers
    parts: list[str] = []
    for text, bold, italic in merged:
        if bold and italic:
            parts.append(f"***{text}***")
        elif bold:
            parts.append(f"**{text}**")
        elif italic:
            parts.append(f"*{text}*")
        else:
            parts.append(text)

    return "".join(parts)


def para_to_markdown(paragraph):
    """Convert a single python-docx Paragraph to its Markdown representation.

    Rules:
        - Heading 1-6  →  # ~ ###### heading
        - Center align  →  <p align="center">text</p>
        - Right align   →  <p align="right">text</p>
        - Normal        →  plain text (with inline bold/italic)

    Returns:
        str or None: Markdown string, or None if the paragraph is empty.
    """
    # Check for heading style
    style_name = paragraph.style.name if paragraph.style else ""
    heading_match = re.match(r"^Heading\s*(\d+)$", style_name, re.IGNORECASE)
    if heading_match:
        level = int(heading_match.group(1))
        level = max(1, min(6, level))  # clamp 1-6
        text = runs_to_markdown(paragraph).strip()
        if not text:
            return None
        return f"{'#' * level} {text}"

    # Build inline-formatted text
    text = runs_to_markdown(paragraph).strip()
    if not text:
        return None

    # Alignment via HTML <p> tag (VitePress renders raw HTML)
    alignment = paragraph.alignment
    if alignment == WD_ALIGN_PARAGRAPH.CENTER:
        return f'<p align="center">{text}</p>'
    elif alignment == WD_ALIGN_PARAGRAPH.RIGHT:
        return f'<p align="right">{text}</p>'

    return text


def docx_to_md(docx_path, md_path, status="finished"):
    """Convert a single .docx file to a VitePress Markdown file.

    - Extracts title from the first non-empty paragraph.
    - Writes YAML frontmatter (title, aside: false, status).
    - Emits an H1 heading, all body paragraphs, and a trailing <ChapterStatus />.
    - Warns via stdout if the target .md already exists.

    Args:
        docx_path:  Path to the source .docx file.
        md_path:    Destination .md path (will be overwritten).
        status:     Status string for frontmatter (default: 'finished').
    """
    doc = Document(str(docx_path))

    # --- Extract title from first non-empty paragraph (plain text, no formatting) ---
    title = None
    for para in doc.paragraphs:
        t = para.text.strip()  # plain text — no bold/italic markers in frontmatter
        if t:
            title = t
            break

    if not title:
        title = Path(docx_path).stem

    # --- Build markdown output ---
    lines: list[str] = []
    lines.append("---")
    lines.append(f'title: "{title}"')
    lines.append("aside: false")
    lines.append(f"status: {status}")
    lines.append("---")
    lines.append("")
    lines.append(f"# {title}")
    lines.append("")

    title_used = False
    for para in doc.paragraphs:
        md_line = para_to_markdown(para)
        if md_line is None:
            continue
        # Skip the first non-empty paragraph (already used as title)
        if not title_used:
            title_used = True
            continue
        lines.append(md_line)
        lines.append("")

    lines.append("<ChapterStatus />")
    lines.append("")  # trailing newline

    # --- Warn if target exists ---
    md_path = Path(md_path)
    if md_path.exists():
        print(f"[WARN] Overwriting existing file: {md_path}")

    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(lines), encoding="utf-8")


# =============================================================================
# Filename Utilities
# =============================================================================


def extract_chapter_number(filename):
    """Extract leading chapter number from a .docx filename.

    Handles both space and underscore separators after the number.
    Examples:
        '0. Chapter 0 Title.docx'  → '0'
        '1. Chapter 1 Title.docx'  → '1'
        '10. Chapter 10 Title.docx' → '10'

    Returns:
        str or None: The chapter number as a string, or None if not found.
    """
    # Pattern: digits at start, optional dot, optional separator (space/_)
    m = re.match(r"^(\d+)\s*\.", str(Path(filename).name))
    if m:
        return m.group(1)
    return None


def _sort_key_docx(path):
    """Sort key: chapter number as int, fallback to filename."""
    num = extract_chapter_number(path.name)
    return (int(num), path.name) if num else (999999, path.name)


# =============================================================================
# Batch Conversion
# =============================================================================


def batch_convert(source_dir, output_dir):
    """Convert all .docx files in *source_dir* to Markdown in *output_dir*.

    - Files are sorted by extracted chapter number.
    - The highest-numbered chapter gets status 'inprogress'; all others 'finished'.
    - Output filenames: chapter-{num}.md

    Args:
        source_dir: Directory containing .docx chapter files.
        output_dir: Directory to write .md files into.
    """
    source = Path(source_dir)
    output = Path(output_dir)

    if not source.is_dir():
        print(f"[ERROR] Source directory not found: {source}", file=sys.stderr)
        sys.exit(1)

    # Collect and sort .docx files
    docx_files = sorted(source.glob("*.docx"), key=_sort_key_docx)
    if not docx_files:
        print(f"[WARN] No .docx files found in {source}")
        return

    # Determine chapter numbers and max
    chapter_entries: list[tuple[str, Path]] = []  # (num_str, path)
    max_num_int = -1

    for fp in docx_files:
        num_str = extract_chapter_number(fp.name)
        if num_str is None:
            print(f"[SKIP] Cannot extract chapter number from: {fp.name}")
            continue
        num_int = int(num_str)
        chapter_entries.append((num_str, fp))
        if num_int > max_num_int:
            max_num_int = num_int

    if not chapter_entries:
        print("[ERROR] No files had valid chapter numbers.", file=sys.stderr)
        sys.exit(1)

    max_num_str = str(max_num_int)

    total = len(chapter_entries)
    for idx, (num_str, docx_path) in enumerate(chapter_entries, start=1):
        status = "inprogress" if num_str == max_num_str else "finished"
        md_filename = f"chapter-{num_str}.md"
        md_path = output / md_filename

        print(f"[{idx}/{total}] {docx_path.name} → {md_filename}  [{status}]")
        docx_to_md(docx_path, md_path, status=status)

    print(f"\nDone. {total} chapter(s) converted to {output}")


# =============================================================================
# CLI
# =============================================================================


def main():
    DEFAULT_SOURCE = (
        r"C:\path\to\your\docx\source"
        r"\3. 第三次重置宇宙\如果有灵感就写的正文"
    )
    DEFAULT_OUTPUT = "output/chapters"

    parser = argparse.ArgumentParser(
        description="Convert .docx novel chapters to VitePress Markdown."
    )
    parser.add_argument(
        "--source-dir",
        default=DEFAULT_SOURCE,
        help="Directory containing .docx chapter files.",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT,
        help="Directory to write .md files into.",
    )
    parser.add_argument(
        "--chapter",
        type=int,
        default=None,
        help="Convert a single chapter by number (e.g. --chapter 0).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned conversions without writing files.",
    )
    parser.add_argument(
        "--status",
        default="finished",
        choices=["finished", "inprogress"],
        help="Status for YAML frontmatter (used with --chapter).",
    )

    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    output_dir = Path(args.output_dir)

    # --- Single chapter mode ---
    if args.chapter is not None:
        num = args.chapter
        # Find matching .docx file
        docx_files = sorted(source_dir.glob("*.docx"), key=_sort_key_docx)
        target = None
        for fp in docx_files:
            if extract_chapter_number(fp.name) == str(num):
                target = fp
                break

        if target is None:
            print(
                f"[ERROR] No .docx file found for chapter {num} in {source_dir}",
                file=sys.stderr,
            )
            sys.exit(1)

        md_path = output_dir / f"chapter-{num}.md"

        if args.dry_run:
            print(f"[DRY-RUN] {target.name} → {md_path}  [{args.status}]")
        else:
            print(f"{target.name} → {md_path}  [{args.status}]")
            docx_to_md(target, md_path, status=args.status)
        return

    # --- Batch mode ---
    if args.dry_run:
        docx_files = sorted(source_dir.glob("*.docx"), key=_sort_key_docx)
        if not docx_files:
            print(f"[WARN] No .docx files found in {source_dir}")
            return

        chapter_entries: list[tuple[str, Path]] = []
        max_num_int = -1
        for fp in docx_files:
            num_str = extract_chapter_number(fp.name)
            if num_str is None:
                print(f"[SKIP] Cannot extract chapter number: {fp.name}")
                continue
            num_int = int(num_str)
            chapter_entries.append((num_str, fp))
            if num_int > max_num_int:
                max_num_int = num_int

        max_num_str = str(max_num_int)
        total = len(chapter_entries)
        for idx, (num_str, fp) in enumerate(chapter_entries, start=1):
            status = "inprogress" if num_str == max_num_str else "finished"
            md_path = output_dir / f"chapter-{num_str}.md"
            exists = " (exists)" if md_path.exists() else ""
            print(
                f"[DRY-RUN] [{idx}/{total}] {fp.name} → chapter-{num_str}.md"
                f"  [{status}]{exists}"
            )
        return

    batch_convert(source_dir, output_dir)


if __name__ == "__main__":
    main()
