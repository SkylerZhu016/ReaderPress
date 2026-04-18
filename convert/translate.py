#!/usr/bin/env python3
"""
translate.py — Unified translation module for your novel project.

Translates Chinese novel chapters (.md) to English using OpenAI-compatible APIs.
Supports runtime model selection (Gemini, DeepSeek, Claude) with interactive menu.

Part of the TRANSLATE stage of the reader/convert pipeline.
"""

import os
import sys
import time
import json
import re
import argparse
import hashlib
from pathlib import Path

CONVERT_DIR = Path(__file__).resolve().parent

# Add CONVERT_DIR to sys.path to ensure config.py is importable regardless of working directory
if str(CONVERT_DIR) not in sys.path:
    sys.path.insert(0, str(CONVERT_DIR))

try:
    from config import API_CONFIG
except ImportError:
    API_CONFIG = {}
    print("错误：找不到 config.py，请确保该文件存在于 convert/ 目录下。")
    print("你可以参考 README.md 中的说明创建 config.py。")
    sys.exit(1)

# ── Required: openai ───────────────────────────────────────────────
from openai import OpenAI

# ── Paths (relative to this script) ────────────────────────────────
PROMPT_PATH = CONVERT_DIR / "翻译流程.md"
GLOSSARY_PATH = CONVERT_DIR / "glossary.json"
INPUT_DIR = CONVERT_DIR / "output" / "chapters"
OUTPUT_DIR = CONVERT_DIR / "output" / "en" / "chapters"
TEMP_DIR = CONVERT_DIR / "temp"


# ══════════════════════════════════════════════════════════════════════
#  1. Environment & Model Configuration
# ══════════════════════════════════════════════════════════════════════

def interactive_model_selection() -> str:
    """Show model menu, return model_id."""
    models = list(API_CONFIG.keys())
    print("\nAvailable translation models:")
    for i, name in enumerate(models, 1):
        cfg = API_CONFIG[name]
        print(f"  {i}. {name.title()}  ({cfg.get('model', 'unknown')})")
    num_models = len(models)
    while True:
        try:
            choice = int(input(f"Select model [1-{num_models}]: ").strip())
            if 1 <= choice <= num_models:
                break
        except (ValueError, EOFError):
            pass
        print(f"Please enter a number between 1 and {num_models}.")
    return models[choice - 1]


# ══════════════════════════════════════════════════════════════════════
#  2. Glossary
# ══════════════════════════════════════════════════════════════════════

def read_glossary_from_json(file_path: str) -> str:
    """Read glossary.json, group entries by type, return formatted prompt text."""
    with open(file_path, "r", encoding="utf-8") as f:
        entries = json.load(f)

    groups: dict[str, list[dict]] = {}
    for entry in entries:
        t = entry.get("type", "其他")
        groups.setdefault(t, []).append(entry)

    lines = ["## 翻译名词表"]
    type_order = ["人名", "地点", "概念"]
    for t in type_order:
        if t not in groups:
            continue
        lines.append(f"### {t}")
        for e in groups[t]:
            note = e.get("note", "")
            note_str = f" — {note}" if note else ""
            lines.append(f"- {e['chinese_name']} ({e['english_name']}){note_str}")

    # Append unlisted types
    for t, items in groups.items():
        if t in type_order:
            continue
        lines.append(f"### {t}")
        for e in items:
            note = e.get("note", "")
            note_str = f" — {note}" if note else ""
            lines.append(f"- {e['chinese_name']} ({e['english_name']}){note_str}")

    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════
#  3. API Call
# ══════════════════════════════════════════════════════════════════════

def call_translation_api(
    prompt_text: str,
    stream_output: bool = False,
    client_config: dict | None = None,
) -> str:
    """
    Call OpenAI-compatible API with streaming support and 3 retries (10 s delay).
    Returns the full response text.
    """
    if client_config is None:
        raise ValueError("client_config is required")

    client = OpenAI(
        api_key=client_config["api_key"],
        base_url=client_config["base_url"],
    )

    max_retries = 3
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            if stream_output:
                stream = client.chat.completions.create(
                    model=client_config["model"],
                    messages=[
                        {"role": "system", "content": "You are a literary translator."},
                        {"role": "user", "content": prompt_text},
                    ],
                    stream=True,
                    timeout=300,
                )
                collected = []
                for chunk in stream:
                    delta = chunk.choices[0].delta
                    if delta.content:
                        collected.append(delta.content)
                        print(delta.content, end="", flush=True)
                print()  # trailing newline
                return "".join(collected)
            else:
                resp = client.chat.completions.create(
                    model=client_config["model"],
                    messages=[
                        {"role": "system", "content": "You are a literary translator."},
                        {"role": "user", "content": prompt_text},
                    ],
                    timeout=300,
                )
                return resp.choices[0].message.content or ""
        except Exception as exc:
            last_error = exc
            print(f"\n[API error, attempt {attempt}/{max_retries}]: {exc}", file=sys.stderr)
            if attempt < max_retries:
                print(f"Retrying in 10 seconds...", file=sys.stderr)
                time.sleep(10)

    raise RuntimeError(f"API call failed after {max_retries} attempts.") from last_error


# ══════════════════════════════════════════════════════════════════════
#  4. Response Parsing & Normalization
# ══════════════════════════════════════════════════════════════════════

def parse_api_response(response_text: str) -> str:
    """
    Strip markdown code blocks and the `---` separator that divides
    the AI's analysis notes from the final English translation.
    Returns only the translation body.
    """
    text = response_text.strip()

    # Locate the `---` separator on its own line (after analysis blocks).
    # Take everything after it as the translation.
    parts = re.split(r'\n---\s*\n', text, maxsplit=1)
    if len(parts) > 1:
        text = parts[1].strip()

    # Strip any surviving surrounding ``` code fences.
    text = re.sub(r'^```[a-zA-Z]*\s*\n', '', text)
    text = re.sub(r'\n```\s*$', '', text)

    return text.strip()


def normalize_text(text: str) -> str:
    """
    Convert full-width CJK punctuation to ASCII half-width equivalents
    and normalize line-breaks.
    """
    full_to_half = {
        ord('，'): ',',
        ord('。'): '.',
        ord('．'): '.',
        ord('：'): ':',
        ord('；'): ';',
        ord('！'): '!',
        ord('？'): '?',
        ord('“'): '"',
        ord('”'): '"',
        ord('‘'): "'",
        ord('’'): "'",
        ord('（'): '(',
        ord('）'): ')',
        ord('【'): '[',
        ord('】'): ']',
        ord('《'): '<',
        ord('》'): '>',
        ord('～'): '~',
        ord('—'): '-',
        ord('　'): ' ',   # full-width space
        ord('\u3000'): ' ',
    }
    text = text.translate(full_to_half)

    # Normalize line breaks: 3+ newlines → 2 max
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text


# ══════════════════════════════════════════════════════════════════════
#  5. Smart Chunking
# ══════════════════════════════════════════════════════════════════════

def smart_chunk_text(text: str, target_size: int = 2000) -> list[str]:
    """
    Split text at sentence boundaries (。！？】), then commas (，；),
    avoiding truncation inside quotes.  Returns list of chunk strings.
    """
    if len(text) <= target_size:
        return [text] if text.strip() else []

    # Sentence-level splitting markers (Chinese + English)
    sent_pattern = re.compile(r'([。！？】【\]!?.\n])')
    parts = sent_pattern.split(text)

    # Reassemble sentences
    sentences: list[str] = []
    buf = ""
    for p in parts:
        buf += p
        if sent_pattern.fullmatch(p):
            sentences.append(buf)
            buf = ""
    if buf.strip():
        sentences.append(buf)

    chunks: list[str] = []
    current = ""

    for sent in sentences:
        trial = current + sent
        if len(trial) <= target_size:
            current = trial
        else:
            if current.strip():
                chunks.append(current.strip())
            # If a single sentence exceeds target_size, split at comma / semicolon
            if len(sent) > target_size:
                sub_parts = [sent]
                for pat in [r'([，,;；])', r'([、])']:
                    new_sub: list[str] = []
                    for sp in sub_parts:
                        if len(sp) <= target_size:
                            new_sub.append(sp)
                        else:
                            splits = re.split(pat, sp)
                            seg = ""
                            for piece in splits:
                                seg += piece
                                if re.fullmatch(pat, piece):
                                    new_sub.append(seg)
                                    seg = ""
                            if seg.strip():
                                new_sub.append(seg)
                    sub_parts = new_sub
                # Fold sub-parts into chunks
                for sp in sub_parts:
                    if len(sp) > target_size or not sp.strip():
                        chunks.append(sp.strip())
                    else:
                        if not current.strip():
                            current = sp
                        elif len(current + sp) <= target_size:
                            current += sp
                        else:
                            chunks.append(current.strip())
                            current = sp
                current = ""
            else:
                current = sent

    if current.strip():
        chunks.append(current.strip())

    return chunks


# ══════════════════════════════════════════════════════════════════════
#  6. Previous Translation Context
# ══════════════════════════════════════════════════════════════════════

def compute_source_hash(file_path: str) -> str:
    """Compute SHA-256 hash of a source file's content."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            h.update(block)
    return h.hexdigest()


def is_chapter_current(filename: str, input_path: str) -> bool:
    """
    Check if the chapter's English translation is up-to-date with its Chinese source.

    Returns True if:
      - The English output exists, AND
      - A stored source hash exists, AND
      - The current source hash matches the stored hash.
    Returns False otherwise (needs translation/re-translation).
    """
    en_path = OUTPUT_DIR / filename
    if not en_path.exists():
        return False

    chapter_temp = TEMP_DIR / filename.replace(".md", "")
    hash_file = chapter_temp / ".source_hash"
    if not hash_file.exists():
        return False

    try:
        stored = hash_file.read_text(encoding="utf-8").strip()
    except Exception:
        return False

    current = compute_source_hash(str(input_path))
    return stored == current


def clean_stale_chunk_cache(filename: str) -> None:
    """Remove old chunk cache files when source has changed, preserving the .source_hash slot."""
    chapter_temp = TEMP_DIR / filename.replace(".md", "")
    if not chapter_temp.is_dir():
        return
    for item in chapter_temp.iterdir():
        if item.name == ".source_hash":
            continue
        try:
            item.unlink()
        except Exception:
            pass


def load_previous_translations(
    current_filename: str,
    input_files: list[str],
) -> str:
    """
    Load already-translated files (those before current_filename in input order)
    from output/en/chapters/ as translation memory context.

    Returns a formatted string with title + opening excerpt from each.
    """
    if not OUTPUT_DIR.exists():
        return ""

    # Determine which files come before the current one
    try:
        idx = input_files.index(current_filename)
    except ValueError:
        idx = len(input_files)
    prev_filenames = input_files[:idx]

    context_parts: list[str] = []
    for fname in prev_filenames:
        en_path = OUTPUT_DIR / fname
        if not en_path.exists():
            continue
        try:
            content = en_path.read_text(encoding="utf-8")
        except Exception:
            continue

        # Extract title from # heading
        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else fname

        # Pass the full translated body as context (no truncation —
        # upstream models have 1M+ context windows)
        body = content[title_match.end():] if title_match else content
        excerpt = body.strip()

        context_parts.append(f"## 上一段的翻译 ({title})\n{excerpt}")

    if not context_parts:
        return ""

    return "\n\n".join(context_parts)


# ══════════════════════════════════════════════════════════════════════
#  7. Post-Translation Processing
# ══════════════════════════════════════════════════════════════════════

def extract_title_from_heading(text: str) -> str:
    """Extract the first `# Title` line.  Falls back to 'Untitled'."""
    m = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
    return m.group(1).strip() if m else "Untitled"


def add_vitepress_frontmatter(text: str) -> str:
    """
    Prepend YAML frontmatter using title extracted from the first `# ` heading.
    If frontmatter already exists (second pass), do nothing.
    """
    # Avoid double-wrapping
    if text.lstrip().startswith("---"):
        return text

    title = extract_title_from_heading(text)
    frontmatter = (
        "---\n"
        f'title: "{title}"\n'
        "aside: false\n"
        "status: finished\n"
        "---\n\n"
    )
    return frontmatter + text


def fix_paragraph_spacing(text: str) -> str:
    """
    Ensure double-newline separation between content paragraphs.
    Does NOT add extra lines between frontmatter and content.
    """
    # Split off frontmatter if present
    fm_body = text.split("---", 2)
    if len(fm_body) >= 3 and text.lstrip().startswith("---"):
        front_part = "---" + fm_body[1] + "---\n"
        body = fm_body[2]
    else:
        front_part = ""
        body = text

    # Normalize paragraph spacing: ensure \n\n between blocks
    body = re.sub(r'([^\n])\n(?!\n)([^\n])', r'\1\n\n\2', body)

    # Remove excessive blank lines (3+)
    body = re.sub(r'\n{3,}', '\n\n', body)

    result = (front_part + body.lstrip("\n")).rstrip() + "\n"
    return result


def append_chapter_status(text: str) -> str:
    """Append <ChapterStatus /> component if not already present."""
    if "<ChapterStatus" in text:
        return text
    stripped = text.rstrip()
    return stripped + "\n\n<ChapterStatus />\n"


def postprocess_translation(text: str) -> str:
    """
    Full post-processing pipeline absorbed from fix_translated.py:
      normalize → add frontmatter → fix spacing → append ChapterStatus.
    """
    text = normalize_text(text)
    text = add_vitepress_frontmatter(text)
    text = fix_paragraph_spacing(text)
    text = append_chapter_status(text)
    return text


# ══════════════════════════════════════════════════════════════════════
#  8. Single-File Translation
# ══════════════════════════════════════════════════════════════════════

def translate_single_file(
    input_path: str,
    filename: str,
    prompt_template: str,
    glossary: str,
    stream: bool,
    previous_context: str,
    client_config: dict,
) -> None:
    """
    Full single-file pipeline:
      read → chunk → translate each chunk (with resume via temp/) →
      merge → post-process → write to output/en/chapters/.
    """
    # ── Read source ────────────────────────────────────────────────
    with open(input_path, "r", encoding="utf-8") as f:
        source_text = f.read()

    if not source_text.strip():
        print(f"  [SKIP] {filename} is empty.")
        return

    chunks = smart_chunk_text(source_text)
    print(f"  Source: {len(source_text)} chars → {len(chunks)} chunks")

    # ── Temp dir for chunk resume ──────────────────────────────────
    chapter_temp = TEMP_DIR / filename.replace(".md", "")
    chapter_temp.mkdir(parents=True, exist_ok=True)

    translated_chunks: list[str] = []
    for i, chunk in enumerate(chunks, 1):
        chunk_file = chapter_temp / f"chunk_{i:04d}.txt"
        if chunk_file.exists():
            print(f"    [RESUME] chunk {i}/{len(chunks)} — using cached")
            translated_chunks.append(chunk_file.read_text(encoding="utf-8"))
            continue

        print(f"    Translating chunk {i}/{len(chunks)} ({len(chunk)} chars)...", end="", flush=True)

        # Build prompt: prompt_template + glossary + context + source
        prompt = (
            f"{prompt_template}\n\n"
            f"{glossary}\n"
        )
        if previous_context:
            prompt += f"\n{previous_context}\n"
        prompt += f"\n请翻译以下文本：\n\n{chunk}\n"

        try:
            raw = call_translation_api(prompt, stream_output=stream, client_config=client_config)
            parsed = parse_api_response(raw)
            if not stream:
                print(" done")
        except Exception as exc:
            print(f"\n  [ERROR] chunk {i}: {exc}", file=sys.stderr)
            parsed = f"[TRANSLATION_ERROR: {exc}]"

        translated_chunks.append(parsed)
        chunk_file.write_text(parsed, encoding="utf-8")

    # ── Merge & post-process ───────────────────────────────────────
    merged = "\n\n".join(translated_chunks)
    final = postprocess_translation(merged)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / filename
    out_path.write_text(final, encoding="utf-8")
    print(f"  → {out_path} ({len(final)} chars)")

    # Store source hash so we can detect future changes and skip re-translation
    source_hash = compute_source_hash(input_path)
    hash_file = chapter_temp / ".source_hash"
    hash_file.write_text(source_hash, encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════
#  9. Main Entry Point
# ══════════════════════════════════════════════════════════════════════

def main(
    stream: bool = False,
    model: str | None = None,
    chapter: int | None = None,
    dry_run: bool = False,
) -> None:
    """
    Main translation entry point.

    Parameters (also exposed via CLI):
      stream   — show streaming output
      model    — model name in API_CONFIG (None = interactive)
      chapter  — single chapter number to translate (None = all)
      dry_run  — print config without API calls
    """
    # ── Model selection ────────────────────────────────────────────
    if model is None:
        model = interactive_model_selection()
    else:
        model = model.lower().strip()

    model_cfg = API_CONFIG.get(model, {})
    api_key = model_cfg.get("api_key")
    base_url = model_cfg.get("base_url")
    model_name = model_cfg.get("model")

    if not dry_run:
        if not api_key or not base_url or not model_name or api_key == "your_key_here":
            print(
                f"ERROR: {model} configuration is incomplete or contains placeholder. "
                f"Please configure your API keys in config.py.",
                file=sys.stderr,
            )
            sys.exit(1)

    cfg = {
        "api_key": api_key,
        "base_url": base_url,
        "model": model_name,
    }

    if dry_run:
        print(f"[DRY RUN] Model: {model}")
        print(f"  Base URL: {cfg['base_url']}")
        print(f"  Model:    {cfg['model']}")
        print(f"  Stream:   {stream}")
        print(f"  Chapter:  {chapter if chapter is not None else 'all'}")
        return

    print(f"Using model: {model.title()} ({cfg['model']})")

    # ── Load prompt template ───────────────────────────────────────
    if not PROMPT_PATH.exists():
        print(f"ERROR: Prompt template not found: {PROMPT_PATH}", file=sys.stderr)
        sys.exit(1)
    prompt_template = PROMPT_PATH.read_text(encoding="utf-8")

    # ── Load glossary ──────────────────────────────────────────────
    if not GLOSSARY_PATH.exists():
        print(f"ERROR: Glossary not found: {GLOSSARY_PATH}", file=sys.stderr)
        sys.exit(1)
    glossary_text = read_glossary_from_json(str(GLOSSARY_PATH))

    # ── Collect input files ────────────────────────────────────────
    if not INPUT_DIR.exists():
        print(f"ERROR: Input directory not found: {INPUT_DIR}", file=sys.stderr)
        sys.exit(1)

    all_files = sorted(
        [f.name for f in INPUT_DIR.iterdir() if f.suffix == ".md" and f.name.startswith("chapter-")],
        key=lambda n: int(re.search(r'chapter-(\d+)', n).group(1)),
    )

    if chapter is not None:
        target = f"chapter-{chapter}.md"
        if target in all_files:
            target_files = [target]
        else:
            # Try _beforelang variant
            alt = f"chapter-{chapter}_beforelang.md"
            if alt in [f.name for f in INPUT_DIR.iterdir()]:
                target_files = [alt]
            else:
                print(f"ERROR: Chapter {chapter} not found in {INPUT_DIR}", file=sys.stderr)
                sys.exit(1)
    else:
        target_files = all_files

    if not target_files:
        print("No matching input files found.")
        return

    # ── Translate each file ────────────────────────────────────────
    skipped = 0
    translated = 0
    for idx, filename in enumerate(target_files):
        input_path = INPUT_DIR / filename

        # Check if this chapter is already translated and source unchanged
        if is_chapter_current(filename, str(input_path)):
            print(f"\n[{idx + 1}/{len(target_files)}] {filename} — [SKIP] 已翻译且源文件未改动")
            skipped += 1
            continue

        # Source is new or changed — clear stale chunk cache if hash mismatch
        clean_stale_chunk_cache(filename)

        # Load previous translations for style consistency
        prev_ctx = load_previous_translations(filename, all_files)

        print(f"\n[{idx + 1}/{len(target_files)}] {filename}")
        translate_single_file(
            input_path=str(input_path),
            filename=filename,
            prompt_template=prompt_template,
            glossary=glossary_text,
            stream=stream,
            previous_context=prev_ctx,
            client_config=cfg,
        )
        translated += 1

    if translated == 0 and skipped > 0:
        print(f"\n所有 {skipped} 章均已是最新，无需翻译。")
    else:
        print(f"\n翻译完成：{translated} 章已翻译，{skipped} 章跳过。")


# ══════════════════════════════════════════════════════════════════════
#  CLI
# ══════════════════════════════════════════════════════════════════════

def cli():
    parser = argparse.ArgumentParser(
        description="Translate Chinese novel chapters to English using OpenAI-compatible APIs.",
    )
    parser.add_argument(
        "--model",
        choices=list(API_CONFIG.keys()),
        default=None,
        help="Model backend (skip interactive selection).",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        default=False,
        help="Stream translation output as it arrives.",
    )
    parser.add_argument(
        "--chapter",
        type=int,
        default=None,
        help="Translate a single chapter by number (e.g. 0, 1, ...).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Print configuration without making API calls.",
    )
    args = parser.parse_args()

    main(
        stream=args.stream,
        model=args.model,
        chapter=args.chapter,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    cli()
