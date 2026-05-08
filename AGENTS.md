# AGENTS

Source of truth for working on this repository. Keep this file current; record
important decisions here. All documentation must be in English. If the
developer writes in another language, reply in that language.

## Purpose

`unlocodegen` downloads the UNECE UN/LOCODE release archive, parses the
included XML, and emits a Python module (`build/un_locode.py`) containing a
sorted `UN_LOCODE` tuple of `(code, label)` pairs in the form
`('AD-ALV', 'AD-ALV (Andorra la Vella, Andorra)')`. Subdivisions, when present,
appear between location and country: `'ZW-ZMZ (Zimbabwe, Masvingo, Zimbabwe)'`.

## Guardrails

- Keep it simple. Prefer stdlib over new dependencies.
- A single execution must do the job end-to-end (no chained tools the user
  has to orchestrate).
- Separate configuration from code (`config.toml`).
- Generated artifacts (`download/`, `build/`) are not committed.

## Repository layout

```
unlocodegen.py            # main script (stdlib only)
config.toml               # all configuration
README.md                 # user-facing usage
TODO.md                   # open / done items, kept in sync with reality
docs/
  codelist.sample.xml     # XML schema reference
  un_locode.sample.py     # output format reference
  functionclassifier.md   # reference: <Function> codes
  statusindicators.md     # reference: <Status> codes
download/                 # cached ZIP + extracted tree (gitignored)
build/                    # generated module (gitignored)
```

## Pipeline (`unlocodegen.py`)

1. `load_config()` — read `config.toml`, resolve paths against the repo root.
2. `ensure_zip()` — download the release ZIP only if the cached file is
   missing (atomic via `.part` + rename).
3. `extract_zip()` — extract into a `tempfile.TemporaryDirectory`. Repo state
   stays clean.
4. `load_countries()` — fetch ISO-3166-1 CSV from `iso_source`, build
   `{alpha2: name}`. Column names are picked from configurable candidate
   lists.
5. `load_subdivisions()` — parse `SubdivisionCodes.csv` (no header:
   `country, code, name, type`) into `{(cc, code): name}`.
6. `parse_locodes()` — stream XML via `iterparse`. Skip header entries that
   have no `<Location>`. Choose `<NameWoDiacritics>` or `<Name>` based on
   `use_name_wo_diacritics`, with the other as fallback.
7. `format_entry()` — build `(code, label)`. When
   `use_name_wo_diacritics=true`, subdivision names are normalised via
   `unicodedata.normalize("NFKD")` + combining-mark filter (the CSV only
   ships the diacritic variant).
8. `write_module()` — write a deterministic, sorted Python module with a
   header that includes the configured release URL.

## Configuration keys (`config.toml`)

| Key | Purpose |
| --- | --- |
| `source` | UNECE release ZIP URL (also embedded in the output header). |
| `zip` | Local cache path for the ZIP. |
| `input` | XML path inside the extracted archive. |
| `subdivisions` | Subdivision CSV path inside the extracted archive. |
| `output` | Destination Python module. |
| `use_name_wo_diacritics` | `true` → use `<NameWoDiacritics>` and strip diacritics from subdivision names. |
| `iso_source` | URL of an ISO-3166-1 CSV used for country names. |
| `iso_name_columns` / `iso_code_columns` | Candidate column names in the ISO CSV. |

## Decisions

- **Stdlib only** (Python 3.11+: `tomllib`, `urllib`, `zipfile`,
  `xml.etree.ElementTree`, `csv`, `unicodedata`).
- **No filtering** by `<Status>` or `<Function>`. Every entry with a
  `<Location>` is emitted. Header entries without `<Location>` are skipped
  because they cannot form a `CC-LLL` code.
- **ZIP caching**: existing file at `zip` is reused. To force a refresh,
  delete the file. (A `--force` flag is on the TODO list.)
- **Extraction is ephemeral**: always into a temp directory. The
  pre-extracted `download/release/` tree is not relied on.
- **Country names** come from a configurable ISO source (default:
  datahub.io). Swapping the URL must not require code changes.
- **Subdivision names** come from `SubdivisionCodes.csv` shipped inside the
  ZIP. Fallback when an entry is missing: emit the bare subdivision code.
- **Output is sorted** ascending by `CC-LLL` and deduplicated.
- **Output header** includes a fixed UNECE link and the `source` URL from
  config so the generated file is self-describing.

## Workflow notes

- Keep `TODO.md` in sync with the actual implementation state. Move items
  between Open and Done as soon as they change.
- Run order for verification:
  1. `python -m py_compile unlocodegen.py`
  2. `python unlocodegen.py`
  3. `python -c "from build.un_locode import UN_LOCODE; print(len(UN_LOCODE))"`
- For offline development, build a fake cache once via
  `cd download && zip -qr artifacts_2026.zip release/` so `ensure_zip` skips
  the network. Delete the file to test the download path.

## Out of scope (for now)

- Pre-filtering by Status / Function (kept as a possible future flag).
- Automated tests.
- Packaging (pyproject / console script).
- `--force` re-download flag.

See `TODO.md` for the live status.
