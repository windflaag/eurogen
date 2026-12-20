# Eurogen Configuration Schema

This document describes the JSON configuration accepted by `main.py`. The same
rules are embedded in the tool and can be printed as JSON Schema:

```sh
./main.py --schema
```

Validation errors include precise paths such as `work[0].start`,
`attachments.Certificate.sha256`, or `profiles.backend.hidden_sections[0]`.
Unknown object fields are reported as warnings; invalid values are errors.

## Top-level object

Required keys:

| Key | Type | Description |
|---|---|---|
| `language` | language | Document language: `it`, `en`, `fr`, `es`, or `de`. |
| `bibliography` | object | Personal/contact information. |
| `work` | array | Work-history entries. |
| `education` | array | Education/training entries. |
| `publications` | array | Publication entries. |
| `deliverables` | array | Deliverable/project entries. |
| `skills` | object | Languages, digital, technical, patents, certificates. |
| `passions` | object | Passions text block. |
| `dream` | object | Professional aspirations text block. |

Optional document-level keys:

| Key | Type | Default | Description |
|---|---|---|---|
| `format` | `"plain"` \| `"latex"` | `"plain"` | Default text format. Plain text is LaTeX-escaped; `latex` treats text as raw LaTeX. |
| `raw_latex` | boolean | `false` | Opt in to raw LaTeX at document level (equivalent to `format: "latex"`). |
| `sections` | array of section keys | all sections | Restrict rendered sections. |
| `hidden_sections` | array of section keys | `[]` | Sections to omit. |
| `section_order` | array of section keys | default order | Preferred section order; unspecified sections follow in default order. |
| `sort` | `"none"` \| `"asc"` \| `"desc"` | `"none"` | Sort dated entries by `start` (work/education) or `year` (publications/deliverables). |
| `profiles` | object | `{}` | Named variants selectable with `--profile NAME`. |

Section keys are: `work`, `education`, `publications`, `deliverables`,
`skills`, `passions`, `dream`, `privacy`, `copyright`.

Default section order is: `work`, `publications`, `deliverables`, `education`,
`skills`, `passions`, `dream`, `privacy`, `copyright`.

### Language

A language can be:

- A code string: `"it"`, `"en"`, `"fr"`, `"es"`, or `"de"`.
- An object with `code` (`it`/`en`/`fr`/`es`/`de`), `name`
  (`italian`/`english`/`french`/`spanish`/`german`), and optional `codec`
  (spellcheck codec override). At least one of `code` or `name` is required.

Legacy forms such as `{"name": "italian", "codec": "it_IT"}` remain supported.
`--language` overrides both config and profile language.

## `bibliography`

Required string fields:

`title`, `name`, `surname`, `abbrv`, `address`, `email`, `git`, `linkedin`,
`gender`, `nationality`.

Optional string fields:

| Key | Description |
|---|---|
| `mobile` | Mobile phone number. |
| `homepage` | Personal or professional website URL. |
| `orcid` | ORCID identifier or URL. |
| `photo` | Profile photo path (relative to the config file) or HTTP(S) URL. Must resolve to PNG/JPEG image content. |

An empty string is allowed for required fields and suppresses rendering where
applicable. `git`/`linkedin` may be full URLs or handles; handles are linked
with the standard GitHub/LinkedIn prefixes.

## Dated entries

### `work` and `education` entries

| Key | Type | Required | Description |
|---|---|---|---|
| `start` | non-empty string | yes | Start date. |
| `end` | string | no | End date; omit, leave blank, or use `present`/`N/A` (localized present label) for ongoing entries. |
| `title` | non-empty string | yes | Role/qualification title. |
| `fields` | array of strings | no | Paragraphs, each rendered as a separate Europass item. Default `[]`. |
| `bullets` | array of strings | no | Bullet items rendered as `ecvitemize`. Default `[]`. |
| `urls` | object | no | Map of non-empty display label to URL target. Default `{}`. Scheme-less targets are normalized to `https://...`. |
| `attachments` | attachment map | no | Map of non-empty display label to attachment. Default `{}`. |
| `minor` | boolean | no | Hidden when short mode is active. Default `false`. |
| `tags` | array of non-empty strings | no | Used by profile tag filters. Default `[]`. |
| `format` | `"plain"` \| `"latex"` | no | Entry-level text format override. |
| `raw_latex` | boolean | no | Entry-level raw LaTeX override. |

### `publications` and `deliverables` entries

Same as `work`/`education`, except the required date field is `year` (a
non-empty string) instead of `start`/`end`.

### `attachments` map

Each value is either:

- A string: an HTTP(S) URL or a local path.
- An object with exactly one of `url` or `path`, plus optional `sha256`:

```json
{
  "Certificate": {
    "url": "https://example.com/certificate.pdf",
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  },
  "Local scan": {
    "path": "scans/certificate.png"
  }
}
```

Rules:

- `sha256` must be 64 hexadecimal characters and is lowered during
  normalization.
- Object `url` values are normalized with `https://` when scheme-less; only
  HTTP(S) URLs are accepted as remote attachments.
- String values containing `http://` or `https://` are remote; otherwise they
  are local paths. Relative local paths resolve from the config file directory.
- Attachment content is detected by magic bytes; supported formats are PDF,
  PNG, and JPEG. Maximum size is 25 MiB.
- PDFs are rendered using their first page (`page=1`); images render directly.
- Attachments are cached under `~/.cache/eurogen` (or
  `$XDG_CACHE_HOME/eurogen`), overrideable with `--cache-dir`.

See `README.md` for `--offline`, `--no-attachments`, short-mode attachment
policy, and cache behavior.

## `skills`

All five keys are required:

```json
"skills": {
  "language": {
    "mothertongue": "Italian",
    "langs": [
      {
        "name": "English",
        "levels": ["C2", "C2", "C1", "B2", "B2"],
        "certificate": {
          "issuer": "Example Board",
          "url": "https://example.com/certificate"
        }
      }
    ]
  },
  "digital": {
    "levels": ["Proficient", "Proficient", "Independent", "Independent", "Basic"]
  },
  "tech": {
    "Languages": ["Python", "TypeScript"],
    "Tools": ["Git", "Docker"]
  },
  "patents": [],
  "certificates": []
}
```

### `skills.language`

| Key | Type | Description |
|---|---|---|
| `mothertongue` | non-empty string | Required. |
| `langs` | array | Language entries. |

Each language entry requires:

- `name`: non-empty string.
- `levels`: array of exactly 5 non-empty strings (the Europass language-level
  columns; CEFR levels such as `A1`–`C2` are conventional but any non-empty
  strings are accepted).
- `certificate`: object with non-empty `issuer` and URL `url`.

### `skills.digital`

Required `levels`: array of exactly 5 values, each one of `Basic`,
`Independent`, or `Proficient`.

### `skills.tech`

Free-form object mapping category names to arrays of strings.

### `skills.patents`

Array of objects with required non-empty strings: `title`, `issuer`, `start`,
`end`.

Optional: `minor` (boolean, default `false`), `tags` (array of non-empty
strings, default `[]`), `bullets` (array of strings, default `[]`), `format`,
`raw_latex`.

### `skills.certificates`

Array of objects with required non-empty strings: `title`, `name`, `number`,
`score`.

Optional: `minor`, `tags`, `bullets`, `format`, `raw_latex` (same as patents).

## `passions` and `dream`

Each section block requires `text` (string) and accepts optional `minor`
(boolean, default `false`), `tags` (array of non-empty strings, default `[]`),
`format`, and `raw_latex`.

When a profile has tag filters, a `passions`/`dream` block whose tags do not
match is omitted (with `include_tags`) or hidden (with `exclude_tags`).

## `profiles`

`profiles` maps a profile name to a profile object selectable with
`--profile NAME`.

| Key | Type | Description |
|---|---|---|
| `language` | language | Override document language. |
| `short` | boolean | Enable/disable short mode unless `--short` is passed. |
| `include_tags` | array of non-empty strings | Keep only entries/blocks matching at least one tag. Untagged entries are omitted while a non-empty list is set. |
| `exclude_tags` | array of non-empty strings | Hide entries/blocks matching any tag. Exclude takes precedence over include. |
| `hidden_sections` | array of section keys | Omitted sections; merged with document `hidden_sections`. |
| `section_order` | array of section keys | Preferred section order; replaces document `section_order`. |
| `attachments` | boolean | Enable/disable entry attachments for this profile. |

Behavior:

- Tag filtering applies to `work`, `education`, `publications`, `deliverables`,
  `skills.patents`, `skills.certificates`, `passions`, and `dream`.
- Profile `hidden_sections` are merged with document `hidden_sections`;
  profile `section_order` overrides the document order.
- Short mode skips attachments unless the profile explicitly sets
  `"attachments": true`.
- Profile `"attachments": false` disables attachments in full mode too.
- Explicit CLI flags (`--language`, `--short`, `--no-attachments`) override
  profile values.
- Selecting an undefined profile is a configuration error (exit code `3`).

## Text formatting

- `format: "plain"` (default): LaTeX special characters are escaped, and inline
  `**bold**` / `*italic*` markup is converted safely.
- `format: "latex"` or `raw_latex: true`: text is emitted as raw LaTeX.
- Entry-level settings override document-level settings. If an entry sets
  neither, document defaults apply.

## Normalization and defaults

Before rendering, defaults are applied (`fields`, `bullets`, `urls`,
`attachments`, `tags`, `minor`, `sort`, `format`, etc.). URLs without a scheme
in `urls` and certificate `url` fields get `https://`. Language objects and
profile language overrides are normalized through the locale table.

## Minimal example

```json
{
  "language": "it",
  "bibliography": {
    "title": "MSc",
    "name": "Ada",
    "surname": "Lovelace",
    "abbrv": "",
    "address": "London",
    "email": "ada@example.com",
    "git": "ada",
    "linkedin": "ada",
    "gender": "",
    "nationality": "British",
    "mobile": "+44 000 000 000"
  },
  "work": [
    {
      "start": "2024-01",
      "end": "present",
      "title": "Engineer",
      "fields": ["Built **reliable** systems."],
      "bullets": ["First achievement", "Second achievement"],
      "tags": ["engineering"],
      "attachments": {"Certificate": {"path": "certificate.pdf"}}
    }
  ],
  "publications": [],
  "deliverables": [],
  "education": [],
  "skills": {
    "language": {
      "mothertongue": "English",
      "langs": []
    },
    "digital": {
      "levels": ["Proficient", "Proficient", "Independent", "Independent", "Basic"]
    },
    "tech": {"Languages": ["Python"]},
    "patents": [],
    "certificates": []
  },
  "passions": {"text": "Open source"},
  "dream": {"text": "Reliable software"},
  "profiles": {
    "short_en": {
      "language": "en",
      "short": true,
      "include_tags": ["engineering"]
    }
  }
}
```
