# NCERT Class 8 — Source of Truth

This document records the NCERT textbook URLs Josh Tutor ingests, and *how* each code was verified. Update this file whenever the manifest changes.

## Host

All textbook PDFs live at:

```
https://ncert.nic.in/textbook/pdf/<code><suffix>.pdf
```

- `<code>` is NCERT's 5–6-character book code (e.g. `hemh1` = Mathematics Class VIII).
- `<suffix>` is `01`..`NN` for per-chapter files, or `ps` for the printable-book (full) PDF.

## Curricula in play (April 2026)

NCERT is mid-rollout of the NEP 2020 curriculum. For Class 8 both sets exist:

| | Legacy (pre-NEP) | NEP 2020 (new) |
|---|---|---|
| Math | `hemh1` — *Mathematics* (16 chapters) | `hegp1` — *Ganita Prakash* Part I (bundled only) |
| Science | `hesc1` — *Science* (13 chapters, post-rationalisation) | `hecu1` — *Curiosity* (bundled only) |
| English | `hehd1` — *Honeydew* (10), `hehh1` — *It So Happened* (11) | `hepr1` — *Poorvi* (bundled only) |
| SST — History | `hehs1` — *Our Pasts III* (10) | pending |
| SST — Geography | `hess1` — *Resources and Development* (6) | pending |
| SST — Civics | `hess4` — *Social and Political Life III* (10) | pending |
| Hindi — Vasant | `hhvs1` — *Vasant Bhag 3* (15) | pending |
| Hindi — Bharat | `hhbk1` — *Bharat Ki Khoj* (9) | pending |
| Hindi — Durva | `hhdv1` — *Durva Bhag 3* (18) | pending |
| Computer Science | (no native NCERT Class 8 CS textbook) | pending |

## Verification

The following URLs were confirmed live via web search (April 2026):

- `https://ncert.nic.in/textbook/pdf/hemh1ps.pdf` — Mathematics (Class VIII) full book
- `https://ncert.nic.in/textbook/pdf/hesc1ps.pdf` — Science (Class VIII) full book
- `https://ncert.nic.in/textbook/pdf/hehd1ps.pdf` — Honeydew full book
- `https://ncert.nic.in/textbook/pdf/hegp1ps.pdf` — Ganita Prakash Part I full book
- `https://ncert.nic.in/textbook/pdf/hecu1ps.pdf` — Curiosity full book
- `https://ncert.nic.in/textbook/pdf/hepr1ps.pdf` — Poorvi full book

Per-chapter URLs (e.g. `hemh101.pdf`, `hemh102.pdf`, ...) follow the `<code><NN>.pdf` pattern. The fetcher verifies by magic-byte check (`%PDF`) and skips non-PDF responses so typos surface as "not-pdf" errors.

## Computer Science

NCERT does not publish a Class 8 Computer Science textbook. Options for later:

- CBSE's own *Computer Applications* (if the school distributes it)
- Sumita Arora / Preeti Arora Class 8 CS (third-party, widely used — copyright permitting)
- An open curriculum like Code.org's Class 8 equivalent

Leave `cs` empty in the manifest until the cofounder chooses.

## Usage

```bash
# List what would be downloaded for the legacy curriculum (all subjects)
python scripts/fetch_ncert.py --dry-run

# Download one subject
python scripts/fetch_ncert.py --subject science

# Download everything, legacy curriculum (default)
python scripts/fetch_ncert.py

# Switch to NEP 2020 books
python scripts/fetch_ncert.py --curriculum nep2020

# Force re-download (e.g. after rationalisation updates)
python scripts/fetch_ncert.py --force
```

Files land under `backend/data/pdfs/<subject>/<slug>/<NN>.pdf` (per-chapter)
or `backend/data/pdfs/<subject>/<slug>.pdf` (full book).

## When NCERT rationalises or renumbers

NCERT periodically drops or renumbers chapters (the 2023–24 rationalisation removed ~30% of Class 8 Science chapters, for example). After each academic year's release:

1. Re-run `fetch_ncert.py --dry-run` to flag new "http:404" errors.
2. Update `scripts/ncert_manifest.yaml` chapter counts.
3. Update this doc's verification table.
4. Re-run `/api/pdf/ingest-all` on the backend.
