# Europass CV Generator

## Instructions

 - Fill `cv.json` fields with informations (i leave mine inside that file as example)
 - Call `./main.py`
 - Use and distribute `cv.pdf`

## CLI

Run `./main.py --help` for all options. Common examples:

```sh
./main.py -s                              # short CV from cv.json -> cv.pdf + cv.tex
./main.py -c path/cv.json -o out/cv.pdf   # explicit config and output paths
./main.py --validate --json               # validate config, machine-readable output
./main.py --schema                        # print the input JSON Schema
./main.py --no-attachments --no-tex       # skip attachments and external .tex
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
- Optional contact fields in `bibliography`: `mobile`, `homepage`, `orcid`, and `photo` (local path relative to the config or HTTP(S) URL).
- Use `./main.py --schema` for the full JSON schema.

## Backlog
 - Only italian language supported

## Changelog

### 1.0.0

 - Original