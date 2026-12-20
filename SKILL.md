---
name: eurogen
description: >-
  Use eurogen to create, update, validate, and compile Europass CVs from JSON
  configuration with main.py. Trigger when the user asks to edit cv.json, add
  or update CV entries/skills/attachments, create a profile or language variant,
  validate CV configuration, render cv.pdf/cv.tex, or work on the eurogen repo.
---

# Eurogen CV Generator

`eurogen` is a single-file, Python-stdlib-only Europass CV generator. The
runtime is `main.py`; configuration is JSON (`cv.json` by default). Full field
reference is in `SCHEMA.md`; CLI and behavior details are in `README.md`.

## Requirements

It is required to have an installation of Python3 and Latex with the EuropassCV Latex document class.

## Workflow

1. **Inspect before editing**
   - Read the target config (`cv.json` or the user-supplied `--config` path).
   - Check `SCHEMA.md` for required keys and field rules.
   - Preserve existing personal data and unrelated fields. Never invent
     credentials, dates, certificates, or URLs.

2. **Edit configuration**
   - Use plain strings by default; inline `**bold**` and `*italic*` markup is
     supported. Use `"format": "latex"` or `"raw_latex": true` only when raw
     LaTeX is explicitly needed.
   - Work/education entries require `start` and `title`; publications/deliverables
     require `year` and `title`.
   - `fields` are separate paragraphs; `bullets` render as bullet lists.
   - Local attachment/photo paths resolve relative to the config file directory.
   - Prefer `tags` + `profiles` for variants instead of duplicating the CV.

3. **Validate**
   ```sh
   ./main.py --config path/to/cv.json --validate --json
   ./main.py --config path/to/cv.json --profile NAME --validate --json
   ```
   Exit `0` means valid; exit `3` means configuration errors. Fix all errors at
   the reported JSON paths (for example `work[0].start`). Treat unknown-field
   warnings as intentional only when the field is truly extra.

4. **Compile**
   ```sh
   ./main.py --config path/to/cv.json --output out/cv.pdf --json
   ./main.py --config path/to/cv.json --profile backend -s --no-attachments --json
   ```
   Common options:
   - `-s` / `--short`: hide `minor: true` entries and blocks.
   - `-p NAME` / `--profile NAME`: apply a named profile from `profiles`.
   - `-l {it,en,fr,es,de}` / `--language`: override document language.
   - `--tex PATH` or `--no-tex`: choose or suppress external `.tex` output.
   - `--no-attachments`: skip entry attachment resolution/rendering.
   - `--offline` and `--cache-dir PATH`: use only local files/cached downloads.
   - `-B PATH` / `--build-dir PATH`: keep `.tex`, assets, logs, PDF in a
     persistent build directory for debugging.
   - `-e {auto,pdflatex,tectonic}`: choose the TeX engine.
   - `-v` / `--verbose`: print engine command/output to stderr.
   - `--json`: machine-readable result on stdout (keep stderr separate).

5. **Check result**
   - `--json` success payload includes `ok`, `output`, `tex`, `language`,
     `profile`, `warnings`, and `attachments`.
   - Do not hand-edit generated `cv.pdf` or `cv.tex`; change the JSON config and
     rerun.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `1` | Unexpected error |
| `2` | Invalid CLI usage |
| `3` | Invalid configuration |
| `4` | Missing TeX engine/tool |
| `5` | Attachment download/IO failure |
| `6` | LaTeX compilation failure |
| `7` | Output/IO failure |

## Profiles and variants

- `profiles` maps names to objects with optional `language`, `short`,
  `include_tags`, `exclude_tags`, `hidden_sections`, `section_order`, and
  `attachments`.
- `include_tags` keeps entries matching at least one tag; `exclude_tags` hides
  matches and takes precedence.
- Profile `hidden_sections` merge with document `hidden_sections`; profile
  `section_order` replaces document order.
- Short mode skips attachments unless the profile sets `"attachments": true`.
- `--language`, `--short`, and `--no-attachments` override profile values.

## Attachments

Attachment values may be a string URL/path or:
`{"url": "...", "sha256": "..."}` / `{"path": "...", "sha256": "..."}`.

- Supported content: PDF, PNG, JPEG, detected by magic bytes (25 MiB limit).
- PDFs render their first page; images render via `\includegraphics`.
- Remote downloads use the cache (`--cache-dir`, default
  `~/.cache/eurogen`); `--offline` fails with exit `5` on cache misses.
- A checksum mismatch or unsupported/missing file also exits `5`; no partial
  files are left behind.
- Profile photos use the same resolver and must be images.

## Repository constraints (when editing eurogen itself)

- Keep runtime as the single stdlib-only `main.py`; do not split into modules
  or add third-party dependencies.
- Keep `README.md` and `SCHEMA.md` synchronized with CLI/schema changes.
- Preserve user data and unrelated files. Do not perform destructive git/history
  cleanup.
- After changes run at least:
  ```sh
  python3 -m py_compile main.py
  ./main.py --validate --json
  ./main.py --schema >/dev/null
  git diff --check
  ```
  Regenerate `cv.pdf` / `cv.tex` only by running `main.py`.
