# Europass CV Generator

See `SCHEMA.md` for the configuration reference and `SKILL.md` for agent-skill
usage.

## Instructions

 - Fill `cv.json` fields with informations (i leave mine inside that file as example)
 - Call `./main.py`
 - Use and distribute `cv.pdf`

## CLI

Run `./main.py --help` for all options. Common examples:

```sh
./main.py -s                              # short CV from cv.json -> cv.pdf + cv.tex
./main.py -c path/cv.json -o out/cv.pdf   # explicit config and output paths
./main.py --profile backend -o backend.pdf  # apply a named profile from the config
./main.py --validate --json               # validate config, machine-readable output
./main.py --schema                        # print the input JSON Schema
./main.py --no-attachments --no-tex       # skip attachments and external .tex
./main.py --offline --cache-dir cache/    # use local files and a persistent cache only
```

Exit codes: `0` success, `1` unexpected error, `2` CLI usage, `3` config error,
`4` missing TeX engine, `5` attachment error, `6` LaTeX compilation error,
`7` output/IO error.

## Content options

Plain text is escaped by default. Inline `**bold**` and `*italic*` markup is supported in plain mode; set `"format": "latex"` or `"raw_latex": true` at document or entry level to opt out of escaping.

```json
{
  "sort": "desc",
  "section_order": ["work", "education", "skills"],
  "hidden_sections": ["dream"],
  "work": [
    {
      "start": "2024",
      "end": "present",
      "title": "Developer",
      "fields": ["Plain paragraph"],
      "bullets": ["First bullet", "Second bullet"]
    }
  ]
}
```

- Work and education entries accept an omitted `end`, or `present`/`N/A`, for ongoing roles; the localized "Present" label is rendered.
- `bullets` renders as an `ecvitemize` list. `fields` remains a list of separate items.
- `sort` accepts `none` (default), `asc`, or `desc` and sorts dated entries by `start` or `year`.
- `sections`, `hidden_sections`, and `section_order` select and reorder sections while preserving the classic order by default.
- Entries support `minor: true` (hidden in short mode) and `tags: [...]` for profile filtering.
- Optional contact fields in `bibliography`: `mobile`, `homepage`, `orcid`, and `photo` (local path relative to the config or HTTP(S) URL).
- Use `./main.py --schema` for the full JSON schema.

## Profiles and variants

Define named variants under top-level `profiles` and select one with
`--profile NAME`:

```json
{
  "profiles": {
    "backend": {
      "language": "en",
      "short": true,
      "include_tags": ["backend"],
      "exclude_tags": ["academic"],
      "hidden_sections": ["dream"],
      "section_order": ["work", "education", "skills", "publications"],
      "attachments": false
    }
  }
}
```

- `include_tags` keeps work, education, publication, deliverable, patent,
  certificate, passion, and dream entries with at least one matching tag (untagged
  entries are omitted while an include list is set).
- `exclude_tags` removes entries with any matching tag and takes precedence over
  `include_tags`.
- Profile `hidden_sections` are merged with document `hidden_sections`; a profile
  `section_order` replaces the document `section_order`.
- Profile `language`, `short`, and `attachments` override document defaults.
  Explicit CLI flags (`--language`, `--short`, `--no-attachments`) take precedence
  over the profile.
- `minor: true` entries and text blocks stay hidden whenever short mode is active,
  whether from `--short` or profile `short: true`.
- Selecting an undefined profile fails with exit code `3`. Use
  `--validate --profile NAME` to check a variant without compiling.

## Build behavior

- The TeX engine is detected with `shutil.which`: `--engine auto` prefers
  `pdflatex`, then `tectonic`; missing engines fail with exit code `4`.
- The generated `.tex`, assets, logs, and final PDF are written inside the build
  directory. A temporary build directory is removed on success or failure;
  `--build-dir` keeps it for inspection.
- Attachments and config-relative files resolve from the config directory.
  `--tex` defaults to the output path with a `.tex` suffix.
- Engine output is captured; compile failures return exit code `6` with the tail
  of the engine output/log, leaving any existing output PDF untouched.
- The final PDF and optional `.tex` are copied atomically into place (temporary
  file in the destination directory followed by rename); IO failures return exit
  code `7`.

## Attachments

Entry attachments may be a URL, a local path (relative paths resolve from the
config directory), or an object with `url`/`path` and an optional SHA-256
checksum:

```json
{
  "attachments": {
    "Certificate": {
      "url": "https://example.com/certificate.pdf",
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    },
    "Photo": "photos/photo.png"
  }
}
```

- Attachments are downloaded with the Python standard library, with timeouts,
  HTTP status checks, and a 25 MiB size limit.
- Downloads are cached under `~/.cache/eurogen` (or `$XDG_CACHE_HOME/eurogen`),
  overridable with `--cache-dir`. Cache filenames use a URL hash, a sanitized
  basename, and a whitelisted PDF/PNG/JPEG extension.
- `--offline` uses only local files and cached downloads; uncached URLs fail
  with exit code `5`.
- `--no-attachments` skips entry attachment downloads and rendering entirely.
- Short mode (`--short`) skips entry attachments unless the selected profile
  explicitly sets `"attachments": true`. A profile with `"attachments": false`
  disables attachments in full mode as well.
- PDF attachments include their first page via `\includegraphics`;
  PNG/JPEG images are included as images. Files are copied into safe ASCII
  filenames inside the build directory, so special characters in original
  filenames do not affect LaTeX.
- Profile `photo` accepts a local path or URL and uses the same download cache.

## Languages

Supported document languages: `it` (Italian), `en` (English), `fr` (French),
`es` (Spanish), and `de` (German). Select one via `--language` or the config:

```json
{"language": "en"}
```

The legacy object form is still accepted, e.g.
`{"language": {"name": "french", "codec": "fr_FR"}}`. Section headings, link and
attachment labels, the “Present” label, privacy notice, copyright notice, and
Europass class/Babel language options are derived from the embedded locale table.

## Changelog

### 1.0.0

 - Original