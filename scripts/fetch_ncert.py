#!/usr/bin/env python3
"""Download CBSE Class 8 NCERT textbook PDFs per scripts/ncert_manifest.yaml.

Usage:
  python scripts/fetch_ncert.py                    # fetch legacy curriculum, all subjects
  python scripts/fetch_ncert.py --dry-run          # list URLs, no downloads
  python scripts/fetch_ncert.py --subject science  # single subject
  python scripts/fetch_ncert.py --curriculum nep2020
  python scripts/fetch_ncert.py --force            # re-download existing files
  python scripts/fetch_ncert.py --full-book        # skip per-chapter; download the bundled PDF
  python scripts/fetch_ncert.py --include-cs       # also attempt CS ingestion

Files land in backend/data/pdfs/<subject>/<book-slug>/<NN>.pdf
(per-chapter mode) or backend/data/pdfs/<subject>/<book-slug>.pdf (full-book mode).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import httpx
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = REPO_ROOT / "scripts" / "ncert_manifest.yaml"
OUT_ROOT = REPO_ROOT / "backend" / "data" / "pdfs"

USER_AGENT = "josh-tutor-fetcher/0.1 (+https://b2studio.tail2e8f81.ts.net)"


def load_manifest() -> dict:
    with MANIFEST.open() as f:
        return yaml.safe_load(f)


def chapter_url(base: str, code: str, n: int) -> str:
    return f"{base}/{code}{n:02d}.pdf"


def full_book_url(base: str, code: str) -> str:
    return f"{base}/{code}ps.pdf"


def plan_downloads(
    manifest: dict,
    *,
    curriculum: str,
    subjects: list[str] | None,
    include_cs: bool,
    full_book: bool,
) -> list[tuple[Path, str]]:
    base = manifest["base_url"]
    curr = manifest["curricula"].get(curriculum, {})
    jobs: list[tuple[Path, str]] = []
    for subject, books in curr.items():
        if subjects and subject not in subjects:
            continue
        if subject == "cs" and not include_cs:
            continue
        for book in books or []:
            code = book["code"]
            slug = book["slug"]
            chapters = book.get("chapters", 0)
            only_full = book.get("full_book_only", False)
            if full_book or only_full or not chapters:
                dest = OUT_ROOT / subject / f"{slug}.pdf"
                jobs.append((dest, full_book_url(base, code)))
            else:
                for n in range(1, chapters + 1):
                    dest = OUT_ROOT / subject / slug / f"{n:02d}.pdf"
                    jobs.append((dest, chapter_url(base, code, n)))
    return jobs


async def download_one(
    client: httpx.AsyncClient, url: str, dest: Path, force: bool
) -> tuple[str, str]:
    if dest.exists() and not force:
        return ("skip", url)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        resp = await client.get(url, timeout=httpx.Timeout(60.0, connect=10.0))
    except httpx.HTTPError as exc:
        return (f"error:{type(exc).__name__}", url)
    if resp.status_code != 200:
        return (f"http:{resp.status_code}", url)
    if not resp.content or not resp.content.lstrip().startswith(b"%PDF"):
        return ("not-pdf", url)
    dest.write_bytes(resp.content)
    return ("ok", url)


async def run(jobs: list[tuple[Path, str]], *, force: bool, concurrency: int) -> int:
    sem = asyncio.Semaphore(concurrency)
    results: list[tuple[str, str]] = []

    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT}, follow_redirects=True
    ) as client:

        async def worker(dest: Path, url: str) -> None:
            async with sem:
                status, u = await download_one(client, url, dest, force)
                results.append((status, u))
                marker = {"ok": "✓", "skip": "·"}.get(status, "✗")
                print(f"  {marker} {status:>12s}  {u}", flush=True)

        await asyncio.gather(*(worker(d, u) for d, u in jobs))

    ok = sum(1 for s, _ in results if s == "ok")
    skip = sum(1 for s, _ in results if s == "skip")
    fail = len(results) - ok - skip
    print(f"\n  ok={ok} skip={skip} fail={fail} total={len(results)}")
    return 0 if fail == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--curriculum", default="legacy", choices=["legacy", "nep2020"])
    ap.add_argument("--subject", action="append", dest="subjects", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--full-book", action="store_true")
    ap.add_argument("--include-cs", action="store_true")
    ap.add_argument("--concurrency", type=int, default=6)
    args = ap.parse_args()

    manifest = load_manifest()
    jobs = plan_downloads(
        manifest,
        curriculum=args.curriculum,
        subjects=args.subjects,
        include_cs=args.include_cs,
        full_book=args.full_book,
    )

    print(f"curriculum={args.curriculum}  jobs={len(jobs)}")
    if not jobs:
        print("  (nothing to fetch — check --subject / manifest)")
        return 0

    if args.dry_run:
        for dest, url in jobs:
            print(f"  {url}  ->  {dest.relative_to(REPO_ROOT)}")
        return 0

    return asyncio.run(run(jobs, force=args.force, concurrency=args.concurrency))


if __name__ == "__main__":
    sys.exit(main())
