# TODO

## Open
- [ ] `--force` CLI flag to bypass the local ZIP cache.
- [ ] Optional pre-filtering by `Status` (e.g. drop `XX`, `RR`) and `Function`
      (e.g. drop `0`); currently every entry with a `<Location>` is included.
- [ ] Tests covering: XML parsing, subdivision/country lookup, output
      formatting, and end-to-end against a minimal fixture archive.
- [ ] Packaging (pyproject.toml / console_script) once the API stabilises.
- [ ] Verify behaviour for entries whose `<Subdivision>` code is missing from
      `SubdivisionCodes.csv` (current fallback: emit the bare code).

## Done
- [x] Initial pipeline: download ZIP → extract → parse XML → write module.
- [x] Configuration extracted into `config.toml`.
- [x] Subdivision name enrichment from `SubdivisionCodes.csv`.
- [x] Country name enrichment from a configurable ISO-3166-1 CSV source.
