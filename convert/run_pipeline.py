#!/usr/bin/env python3
"""
Novel Pipeline — Unified CLI for convert, translate, sync, and build.

The single entry point for the entire documentation pipeline:
  convert   — DOCX → MD conversion
  translate — AI-powered translation
  sync      — Sync chapters into docs/
  build     — Build VitePress site
  all       — Run convert → sync → build in sequence

Examples:
    python run_pipeline.py all --verbose
    python run_pipeline.py convert --dry-run
    python run_pipeline.py translate --model deepseek --chapter 5
    python run_pipeline.py sync --diff
    python run_pipeline.py build
"""

import argparse
import subprocess
import sys
from pathlib import Path


# ──────────────────────────────────────────────
#  Path conventions
# ──────────────────────────────────────────────

READER_DIR = Path(__file__).resolve().parent.parent   # reader/
CONVERT_DIR = Path(__file__).resolve().parent           # reader/convert/

DEFAULT_DOCX_SOURCE = Path(
    r"C:\path\to\your\docx\source\chapters"
)
DEFAULT_MD_OUTPUT = CONVERT_DIR / "source"
DEFAULT_DOCS_DIR = READER_DIR / "docs"

SITE_DIST = DEFAULT_DOCS_DIR / ".vitepress" / "dist"


# ──────────────────────────────────────────────
#  Robust module imports
# ──────────────────────────────────────────────

try:
    from docx_to_md import batch_convert
    DOCX_TO_MD_AVAILABLE = True
except ImportError:
    DOCX_TO_MD_AVAILABLE = False

try:
    import translate as translate_module
    TRANSLATE_AVAILABLE = True
except ImportError:
    TRANSLATE_AVAILABLE = False

try:
    import sync_chapters as sync_module
    SYNC_AVAILABLE = True
except ImportError:
    SYNC_AVAILABLE = False


# ──────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────

def _header(text: str) -> None:
    """Print a stage header."""
    print()
    print(f"  {text}")
    print(f"  {'─' * len(text)}")
    print()


def _check_module(available: bool, name: str, command: str) -> None:
    """Exit gracefully if a required module is not available."""
    if not available:
        print(f"[ERROR] Module '{name}' not found, cannot run '{command}'.")
        print(f"        Ensure {name}.py exists in: {CONVERT_DIR}")
        sys.exit(1)


def _resolve_dir(path_str: str, default: Path, label: str) -> Path:
    """Resolve a user-supplied directory path or fall back to default."""
    if path_str:
        p = Path(path_str)
        if not p.is_dir():
            print(f"[WARNING] {label} does not exist: {p}")
            print(f"          Falling back to default: {default}")
            return default
        return p
    return default


def _run_npm_build(dry_run: bool, verbose: bool) -> int:
    """Execute `npm run docs:build` in the reader directory."""
    cmd = ["npm", "run", "docs:build"]
    if dry_run:
        print(f"[DRY-RUN] Would run: {' '.join(cmd)}  (cwd={READER_DIR})")
        print(f"[DRY-RUN] Output would go to: {SITE_DIST}")
        return 0

    print(f"Running: {' '.join(cmd)}")
    print(f"Working directory: {READER_DIR}")
    result = subprocess.run(cmd, cwd=str(READER_DIR), capture_output=not verbose, text=True)

    if verbose:
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)

    return result.returncode


# ──────────────────────────────────────────────
#  Subcommand handlers
# ──────────────────────────────────────────────

def cmd_convert(args: argparse.Namespace) -> int:
    """Handle the `convert` subcommand."""
    _check_module(DOCX_TO_MD_AVAILABLE, "docx_to_md", "convert")

    source_dir = _resolve_dir(args.source_dir, DEFAULT_DOCX_SOURCE, "Source DOCX directory")
    output_dir = _resolve_dir(args.output_dir, DEFAULT_MD_OUTPUT, "Output MD directory")

    print(f"Source DOCX dir : {source_dir}")
    print(f"Output MD dir   : {output_dir}")
    if args.chapter:
        print(f"Chapter filter  : {args.chapter}")
    if args.dry_run:
        from docx_to_md import extract_chapter_number
        docx_files = sorted(source_dir.glob("*.docx"))

        def sort_key(p):
            num = extract_chapter_number(p.name)
            return (int(num), p.name) if num else (999999, p.name)

        docx_files.sort(key=sort_key)

        chapter_entries = []
        for fp in docx_files:
            num_str = extract_chapter_number(fp.name)
            if num_str is None:
                continue

            if args.chapter is not None:
                digits = "".join(c for c in str(args.chapter) if c.isdigit())
                if digits:
                    if digits != num_str:
                        continue
                else:
                    if str(args.chapter) not in fp.name:
                        continue

            chapter_entries.append((num_str, fp))

        print("[DRY-RUN] Would convert:")
        for num_str, fp in chapter_entries:
            print(f"  chapter-{num_str}.md  (from {fp.name})")
        print(f"[DRY-RUN] Total: {len(chapter_entries)} chapters. No files modified.")
        return 0

    if args.chapter is not None:
        from docx_to_md import docx_to_md, extract_chapter_number
        docx_files = sorted(source_dir.glob("*.docx"))

        def sort_key(p):
            num = extract_chapter_number(p.name)
            return (int(num), p.name) if num else (999999, p.name)

        docx_files.sort(key=sort_key)

        max_num_int = -1
        for fp in docx_files:
            num_str = extract_chapter_number(fp.name)
            if num_str is not None:
                try:
                    num_int = int(num_str)
                    if num_int > max_num_int:
                        max_num_int = num_int
                except ValueError:
                    pass

        target = None
        target_num_str = None
        for fp in docx_files:
            num_str = extract_chapter_number(fp.name)
            if num_str is None:
                continue

            digits = "".join(c for c in str(args.chapter) if c.isdigit())
            if digits:
                if digits != num_str:
                    continue
            else:
                if str(args.chapter) not in fp.name:
                    continue

            target = fp
            target_num_str = num_str
            break

        if target is None:
            print(f"[ERROR] No .docx file found for chapter {args.chapter} in {source_dir}", file=sys.stderr)
            return 1

        status = "finished"
        if target_num_str is not None:
            try:
                if int(target_num_str) == max_num_int:
                    status = "inprogress"
            except ValueError:
                pass

        md_path = output_dir / f"chapter-{str(args.chapter)}.md"
        print(f"{target.name} → {md_path}  [{status}]")
        docx_to_md(target, md_path, status=status)
        return 0

    return batch_convert(source_dir=str(source_dir), output_dir=str(output_dir))


def cmd_translate(args: argparse.Namespace) -> int:
    """Handle the `translate` subcommand."""
    _check_module(TRANSLATE_AVAILABLE, "translate", "translate")

    if args.dry_run:
        print(f"[DRY-RUN] Would run translate with:")
        print(f"  model   = {args.model or 'default'}")
        print(f"  stream  = {args.stream}")
        print(f"  chapter = {args.chapter or 'all'}")
        return 0

    return translate_module.main(
        model=args.model,
        stream=args.stream,
        chapter=args.chapter,
    )


def cmd_sync(args: argparse.Namespace) -> int:
    """Handle the `sync` subcommand."""
    _check_module(SYNC_AVAILABLE, "sync_chapters", "sync")

    source_docx_dir = _resolve_dir(
        args.source_docx_dir, DEFAULT_DOCX_SOURCE, "Source DOCX directory"
    )
    md_dir = _resolve_dir(args.md_dir, DEFAULT_MD_OUTPUT, "MD directory")
    docs_dir = _resolve_dir(args.docs_dir, DEFAULT_DOCS_DIR, "Docs directory")

    print(f"Source DOCX dir : {source_docx_dir}")
    print(f"MD dir          : {md_dir}")
    print(f"Docs dir        : {docs_dir}")
    if args.diff:
        print("Mode            : diff (show differences)")
    if args.copy:
        print("Mode            : copy")
    if args.force:
        print("Mode            : force overwrite")
    if args.dry_run:
        print("[DRY-RUN] No files will be modified.")
        return 0

    # Dispatch to the appropriate sync_chapters function based on flags.
    en_md_dir = CONVERT_DIR / "output" / "en" / "chapters"
    if args.diff:
        return sync_module.run_diff(
            source_docx_dir,
            docs_dir / "chapters",
        )
    elif args.copy or args.force:
        return sync_module.run_copy(
            md_dir,
            en_md_dir,
            docs_dir,
            force=args.force,
            dry_run=args.dry_run,
        )
    else:
        return sync_module.run_report(
            source_docx_dir,
            docs_dir / "chapters",
        )


def cmd_build(args: argparse.Namespace) -> int:
    """Handle the `build` subcommand."""
    return _run_npm_build(dry_run=args.dry_run, verbose=args.verbose)


def cmd_all(args: argparse.Namespace) -> int:
    """Handle the `all` subcommand — run the full pipeline."""
    source_docx_dir = _resolve_dir(
        args.source_docx_dir, DEFAULT_DOCX_SOURCE, "Source DOCX directory"
    )
    docs_dir = _resolve_dir(args.docs_dir, DEFAULT_DOCS_DIR, "Docs directory")

    dry = args.dry_run
    verbose = args.verbose
    stages_total = 3 - int(args.skip_convert) - int(args.skip_sync)
    stage_num = 0
    failed = []

    # ── Stage: Convert ─────────────────────────
    if not args.skip_convert:
        stage_num += 1
        _header(f"Stage {stage_num}/{stages_total}: Convert (DOCX → MD)")

        if not DOCX_TO_MD_AVAILABLE:
            print("[ERROR] Module 'docx_to_md' not found, cannot run convert stage.")
            failed.append("convert")
        else:
            if dry:
                print(f"[DRY-RUN] Would run batch_convert(...)")
                print(f"  source_dir = {source_docx_dir}")
                print(f"  output_dir = {DEFAULT_MD_OUTPUT}")
            else:
                print(f"Source: {source_docx_dir}")
                print(f"Output: {DEFAULT_MD_OUTPUT}")
                rc = batch_convert(
                    source_dir=str(source_docx_dir),
                    output_dir=str(DEFAULT_MD_OUTPUT),
                )
                if rc != 0:
                    print(f"[FAILED] Convert stage returned exit code {rc}")
                    failed.append("convert")
                else:
                    print("[OK] Convert stage complete.")
    else:
        print("[SKIP] Convert stage skipped (--skip-convert)")

    # ── Stage: Sync ────────────────────────────
    if not args.skip_sync:
        stage_num += 1
        _header(f"Stage {stage_num}/{stages_total}: Sync (chapters → docs)")

        if not SYNC_AVAILABLE:
            print("[ERROR] Module 'sync_chapters' not found, cannot run sync stage.")
            failed.append("sync")
        else:
            if dry:
                print(f"[DRY-RUN] Would run sync_chapters.sync_report(...)")
                print(f"  source_docx_dir = {source_docx_dir}")
                print(f"  md_dir          = {DEFAULT_MD_OUTPUT}")
                print(f"  docs_dir        = {docs_dir}")
            else:
                print(f"MD source : {DEFAULT_MD_OUTPUT}")
                print(f"Docs dest : {docs_dir}")
                rc = sync_module.sync_report(
                    source_docx_dir=str(source_docx_dir),
                    md_dir=str(DEFAULT_MD_OUTPUT),
                    docs_dir=str(docs_dir),
                )
                if rc != 0:
                    print(f"[FAILED] Sync stage returned exit code {rc}")
                    failed.append("sync")
                else:
                    print("[OK] Sync stage complete.")
    else:
        print("[SKIP] Sync stage skipped (--skip-sync)")

    # ── Stage: Build ───────────────────────────
    stage_num += 1
    _header(f"Stage {stage_num}/{stages_total}: Build (VitePress)")

    rc = _run_npm_build(dry_run=dry, verbose=verbose)
    if rc != 0:
        print(f"[FAILED] Build stage returned exit code {rc}")
        failed.append("build")
    else:
        print("[OK] Build stage complete.")

    # ── Summary ────────────────────────────────
    print()
    print("=" * 50)
    if failed:
        print(f"Pipeline finished with errors in: {', '.join(failed)}")
        print("=" * 50)
        return 1
    else:
        dist_path = SITE_DIST if not dry else f"{SITE_DIST} (dry-run only)"
        print(f"Pipeline complete! Site built at {dist_path}")
        print("=" * 50)
        return 0


# ──────────────────────────────────────────────
#  CLI definition
# ──────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser with all subcommands."""

    # Shared arguments used by every subcommand
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--dry-run", action="store_true",
        help="Preview actions without executing anything.",
    )
    common.add_argument(
        "--verbose", "-v", action="store_true",
        help="Show detailed output.",
    )

    parser = argparse.ArgumentParser(
        prog="run_pipeline",
        description="Novel Pipeline — DOCX → MD → translate → sync → build",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Use '<command> --help' for per-command options.",
    )
    sub = parser.add_subparsers(dest="command", title="commands")

    # ── convert ────────────────────────────────
    p_conv = sub.add_parser(
        "convert", parents=[common],
        help="Convert DOCX chapters to Markdown.",
        description="Run DOCX → MD batch conversion.",
    )
    p_conv.add_argument(
        "--source-dir", default=None,
        help=f"Directory containing .docx files (default: {DEFAULT_DOCX_SOURCE}).",
    )
    p_conv.add_argument(
        "--output-dir", default=None,
        help=f"Directory for output .md files (default: {DEFAULT_MD_OUTPUT}).",
    )
    p_conv.add_argument(
        "--chapter", default=None,
        help="Convert only a specific chapter (e.g. 'chapter-0').",
    )

    # ── translate ──────────────────────────────
    p_trans = sub.add_parser(
        "translate", parents=[common],
        help="Translate chapters using AI.",
        description="Run AI-powered translation on chapters.",
    )
    p_trans.add_argument(
        "--model", default=None,
        help="Model ID to use (e.g. 'deepseek', 'gemini', 'claude').",
    )
    p_trans.add_argument(
        "--stream", action="store_true",
        help="Stream translation output in real-time.",
    )
    p_trans.add_argument(
        "--chapter", default=None,
        help="Translate only a specific chapter (e.g. 'chapter-5').",
    )

    # ── sync ───────────────────────────────────
    p_sync = sub.add_parser(
        "sync", parents=[common],
        help="Sync chapters into docs/ for VitePress.",
        description="Diff, copy, or report on chapter sync status.",
    )
    p_sync.add_argument(
        "--source-docx-dir", default=None,
        help=f"Original DOCX source directory (default: {DEFAULT_DOCX_SOURCE}).",
    )
    p_sync.add_argument(
        "--md-dir", default=None,
        help=f"Directory containing markdown chapters (default: {DEFAULT_MD_OUTPUT}).",
    )
    p_sync.add_argument(
        "--docs-dir", default=None,
        help=f"VitePress docs directory (default: {DEFAULT_DOCS_DIR}).",
    )
    p_sync.add_argument(
        "--diff", action="store_true",
        help="Show differences between source and docs.",
    )
    p_sync.add_argument(
        "--copy", action="store_true",
        help="Copy chapters into docs/.",
    )
    p_sync.add_argument(
        "--force", action="store_true",
        help="Force overwrite existing files during copy.",
    )

    # ── build ──────────────────────────────────
    p_build = sub.add_parser(
        "build", parents=[common],
        help="Build the VitePress site.",
        description="Run `npm run docs:build` to generate the static site.",
    )

    # ── all ────────────────────────────────────
    p_all = sub.add_parser(
        "all", parents=[common],
        help="Run the full pipeline: convert → sync → build.",
        description="Execute the entire pipeline in sequence. Translation is skipped (requires API).",
    )
    p_all.add_argument(
        "--source-docx-dir", default=None,
        help=f"Original DOCX source directory (default: {DEFAULT_DOCX_SOURCE}).",
    )
    p_all.add_argument(
        "--docs-dir", default=None,
        help=f"VitePress docs directory (default: {DEFAULT_DOCS_DIR}).",
    )
    p_all.add_argument(
        "--skip-convert", action="store_true",
        help="Skip the convert (DOCX → MD) stage.",
    )
    p_all.add_argument(
        "--skip-sync", action="store_true",
        help="Skip the sync (chapters → docs) stage.",
    )

    return parser


# ──────────────────────────────────────────────
#  Entry point
# ──────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    handlers = {
        "convert":    cmd_convert,
        "translate":  cmd_translate,
        "sync":       cmd_sync,
        "build":      cmd_build,
        "all":        cmd_all,
    }

    handler = handlers[args.command]
    rc = handler(args)
    sys.exit(rc if rc is not None else 0)


if __name__ == "__main__":
    main()
