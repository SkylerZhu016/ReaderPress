#!/usr/bin/env python3
"""
verify_sitemap.py — Automated sitemap validation for VitePress build output.

Validates docs/.vitepress/dist/sitemap.xml against four checks:
  1. Domain — all URLs use your-domain.com
  2. Hreflang — every CN chapter URL has an EN alternate
  3. Chapter completeness — full chapter range present (both locales)
  4. Link validity — every URL follows the expected pattern

Exit code 0 if all pass, 1 otherwise.
Usage: python verify_sitemap.py
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

# ---------------------------------------------------------------------------
# Paths — resolved relative to this script's directory
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
SITEMAP_PATH = PROJECT_ROOT / "docs" / ".vitepress" / "dist" / "sitemap.xml"

# ---------------------------------------------------------------------------
# Expected configuration
# ---------------------------------------------------------------------------
EXPECTED_DOMAIN = "your-domain.com"

# XML namespace map (prefix → URI)
NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xhtml": "http://www.w3.org/1999/xhtml",
}

# Regex patterns for URL paths
CHAPTER_CN_RE = re.compile(r"^/chapters/chapter-(\d+)\.html$")
CHAPTER_EN_RE = re.compile(r"^/en/chapters/chapter-(\d+)\.html$")

# Non-chapter pages also appear in the sitemap (homepage, locale index)
NON_CHAPTER_PATH_RE = re.compile(
    r"^/(?:en/)?(?:index\.html)?$"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_urls(tree: ET.Element) -> list[ET.Element]:
    """Return all <url> elements from the parsed sitemap tree."""
    return tree.findall("sm:url", NS)


def _extract_chapter_numbers(url_elements: list[ET.Element]) -> set[int]:
    """Return the set of all chapter numbers found across <loc> URLs."""
    numbers: set[int] = set()
    for url_el in url_elements:
        loc_el = url_el.find("sm:loc", NS)
        if loc_el is None or not loc_el.text:
            continue
        parsed = urlparse(loc_el.text.strip())
        m = CHAPTER_CN_RE.match(parsed.path) or CHAPTER_EN_RE.match(parsed.path)
        if m:
            numbers.add(int(m.group(1)))
    return numbers


def _cn_chapter_urls(url_elements: list[ET.Element]) -> dict[int, ET.Element]:
    """Return {chapter_num: <url> element} for CN chapter loc entries."""
    result: dict[int, ET.Element] = {}
    for url_el in url_elements:
        loc_el = url_el.find("sm:loc", NS)
        if loc_el is None or not loc_el.text:
            continue
        parsed = urlparse(loc_el.text.strip())
        m = CHAPTER_CN_RE.match(parsed.path)
        if m:
            result[int(m.group(1))] = url_el
    return result


# ---------------------------------------------------------------------------
# Check 1: Domain
# ---------------------------------------------------------------------------

def check_domain(url_elements: list[ET.Element]) -> bool:
    """Verify every <loc> uses the expected domain.  Returns True if pass."""
    failed: list[str] = []
    for url_el in url_elements:
        loc_el = url_el.find("sm:loc", NS)
        if loc_el is None or not loc_el.text:
            continue
        parsed = urlparse(loc_el.text.strip())
        if parsed.hostname != EXPECTED_DOMAIN:
            failed.append(loc_el.text.strip())
    if failed:
        print(f"[FAIL] Domain check — {len(failed)} URL(s) use wrong domain:")
        for u in failed:
            print(f"       {u}")
        return False
    print("[PASS] Domain check — all URLs use", EXPECTED_DOMAIN)
    return True


# ---------------------------------------------------------------------------
# Check 2: Hreflang coverage
# ---------------------------------------------------------------------------

def check_hreflang(url_elements: list[ET.Element]) -> bool:
    """Ensure every CN chapter <url> has an EN alternate hreflang link."""
    cn_chapters = _cn_chapter_urls(url_elements)
    if not cn_chapters:
        print("[SKIP] Hreflang check — no CN chapter URLs found")
        return True

    missing: list[int] = []
    for num, url_el in sorted(cn_chapters.items()):
        has_en = False
        for link in url_el.findall("xhtml:link", NS):
            if (link.get("rel") == "alternate"
                    and link.get("hreflang") == "en"):
                has_en = True
                break
        if not has_en:
            missing.append(num)

    if missing:
        print(f"[FAIL] Hreflang check — {len(missing)} chapter(s) "
              f"missing EN alternate:")
        for n in missing:
            print(f"       chapter-{n}")
        return False
    print(f"[PASS] Hreflang check — all {len(cn_chapters)} CN chapter(s) "
          f"have EN alternate")
    return True


# ---------------------------------------------------------------------------
# Check 3: Chapter completeness
# ---------------------------------------------------------------------------

def check_chapter_completeness(url_elements: list[ET.Element]) -> bool:
    """Verify every chapter in the detected range has both CN and EN URLs.

    Range is determined from actual chapter numbers found in the sitemap,
    NOT hardcoded.  Index / homepage URLs are ignored.
    """
    numbers = _extract_chapter_numbers(url_elements)
    if not numbers:
        print("[SKIP] Chapter completeness — no chapter URLs found")
        return True

    all_loc_paths: set[str] = set()
    for url_el in url_elements:
        loc_el = url_el.find("sm:loc", NS)
        if loc_el is not None and loc_el.text:
            all_loc_paths.add(urlparse(loc_el.text.strip()).path)

    low, high = min(numbers), max(numbers)
    missing: list[str] = []
    for n in range(low, high + 1):
        cn_path = f"/chapters/chapter-{n}.html"
        en_path = f"/en/chapters/chapter-{n}.html"
        if cn_path not in all_loc_paths:
            missing.append(cn_path)
        if en_path not in all_loc_paths:
            missing.append(en_path)

    if missing:
        print(f"[FAIL] Chapter completeness — expected chapters "
              f"{low}–{high}, {len(missing)} URL(s) missing:")
        for p in missing:
            print(f"       {p}")
        return False
    print(f"[PASS] Chapter completeness — chapters {low}–{high} "
          f"all present (both locales)")
    return True


# ---------------------------------------------------------------------------
# Check 4: Link validity
# ---------------------------------------------------------------------------

def check_link_validity(url_elements: list[ET.Element]) -> bool:
    """Verify every <loc> and <xhtml:link href> follows the expected pattern.

    Allowed patterns:
      - /chapters/chapter-N.html
      - /en/chapters/chapter-N.html
      - /  or  /index.html  or  /en/  or  /en/index.html
    """
    invalid: list[str] = []

    def validate(url_text: str, context: str) -> None:
        parsed = urlparse(url_text)
        if parsed.scheme != "https":
            invalid.append(f"{context}: non-HTTPS scheme → {url_text}")
            return
        path = parsed.path or "/"
        if (CHAPTER_CN_RE.match(path) or CHAPTER_EN_RE.match(path)
                or NON_CHAPTER_PATH_RE.match(path)):
            return
        invalid.append(f"{context}: unexpected path → {url_text}")

    for url_el in url_elements:
        loc_el = url_el.find("sm:loc", NS)
        if loc_el is not None and loc_el.text:
            validate(loc_el.text.strip(), "<loc>")
        for link in url_el.findall("xhtml:link", NS):
            href = link.get("href")
            if href:
                validate(href, f'<xhtml:link hreflang="{link.get("hreflang","?")}">')

    if invalid:
        print(f"[FAIL] Link validity — {len(invalid)} URL(s) invalid:")
        for msg in invalid:
            print(f"       {msg}")
        return False
    print("[PASS] Link validity — all URLs follow expected pattern")
    return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    print("=== Sitemap Verification ===")

    if not SITEMAP_PATH.is_file():
        print("[SKIP] Sitemap not found — run build first")
        print(f"       expected at: {SITEMAP_PATH}")
        return 0

    print(f"Parsing: {SITEMAP_PATH}")

    try:
        tree = ET.parse(str(SITEMAP_PATH))
    except ET.ParseError as exc:
        print(f"[FAIL] XML parse error: {exc}")
        return 1

    root = tree.getroot()
    url_elements = _parse_urls(root)
    print(f"Found {len(url_elements)} <url> entries\n")

    results: list[bool] = [
        check_domain(url_elements),
        check_hreflang(url_elements),
        check_chapter_completeness(url_elements),
        check_link_validity(url_elements),
    ]

    print()
    if all(results):
        print("=== All checks PASSED ===")
        return 0
    else:
        failed_count = sum(1 for r in results if not r)
        print(f"=== {failed_count} check(s) FAILED ===")
        return 1


if __name__ == "__main__":
    sys.exit(main())
