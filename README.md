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

## Backlog
 - Only italian language supported

## Changelog

### 1.0.0

 - Original