#!/usr/bin/env python3
"""Generate a Python module of UN/LOCODE identifiers from the UNECE release.

Pipeline:
    config.toml -> ensure ZIP -> extract -> parse XML + CSVs -> write module.

Run with `python unlocodegen.py`. Configuration lives in config.toml.
"""

from __future__ import annotations

import csv
import io
import os
import shutil
import sys
import tempfile
import tomllib
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent
CONFIG_PATH = REPO_ROOT / "config.toml"


@dataclass(frozen=True)
class Config:
    source: str
    zip_path: Path
    input_relpath: str
    subdivisions_relpath: str
    output_path: Path
    use_name_wo_diacritics: bool
    iso_source: str
    iso_name_columns: tuple[str, ...]
    iso_code_columns: tuple[str, ...]


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def load_config(path: Path = CONFIG_PATH) -> Config:
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    base = path.parent
    return Config(
        source=data["source"],
        zip_path=(base / data["zip"]).resolve(),
        input_relpath=data["input"],
        subdivisions_relpath=data["subdivisions"],
        output_path=(base / data["output"]).resolve(),
        use_name_wo_diacritics=bool(data.get("use_name_wo_diacritics", True)),
        iso_source=data["iso_source"],
        iso_name_columns=tuple(data.get("iso_name_columns", ["Name"])),
        iso_code_columns=tuple(data.get("iso_code_columns", ["Code"])),
    )


def ensure_zip(source: str, zip_path: Path) -> None:
    if zip_path.exists():
        log(f"[zip] reuse {zip_path}")
        return
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = zip_path.with_suffix(zip_path.suffix + ".part")
    log(f"[zip] download {source} -> {zip_path}")
    with urllib.request.urlopen(source) as resp, tmp.open("wb") as out:
        shutil.copyfileobj(resp, out)
    tmp.replace(zip_path)


def extract_zip(zip_path: Path, dest: Path) -> Path:
    log(f"[zip] extract {zip_path} -> {dest}")
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest)
    return dest


def _fetch_text(url: str) -> str:
    log(f"[iso] fetch {url}")
    with urllib.request.urlopen(url) as resp:
        raw = resp.read()
    return raw.decode("utf-8-sig")


def load_countries(cfg: Config) -> dict[str, str]:
    text = _fetch_text(cfg.iso_source)
    reader = csv.DictReader(io.StringIO(text))
    name_col = _pick_column(reader.fieldnames or [], cfg.iso_name_columns)
    code_col = _pick_column(reader.fieldnames or [], cfg.iso_code_columns)
    if not name_col or not code_col:
        raise RuntimeError(
            f"ISO source columns not found. Available: {reader.fieldnames!r}"
        )
    out: dict[str, str] = {}
    for row in reader:
        code = (row.get(code_col) or "").strip().upper()
        name = (row.get(name_col) or "").strip()
        if code and name:
            out[code] = name
    log(f"[iso] {len(out)} countries loaded")
    return out


def _pick_column(available: list[str], candidates: tuple[str, ...]) -> str | None:
    lookup = {c.lower(): c for c in available}
    for cand in candidates:
        if cand.lower() in lookup:
            return lookup[cand.lower()]
    return None


def load_subdivisions(csv_path: Path) -> dict[tuple[str, str], str]:
    """Read SubdivisionCodes.csv (no header: country, code, name, type)."""
    out: dict[tuple[str, str], str] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.reader(fh):
            if len(row) < 3:
                continue
            country, code, name = row[0].strip(), row[1].strip(), row[2].strip()
            if country and code and name:
                out[(country.upper(), code.upper())] = name
    log(f"[sub] {len(out)} subdivisions loaded")
    return out


@dataclass(frozen=True)
class LocodeRecord:
    country: str
    location: str
    name: str
    subdivision: str  # may be empty


def parse_locodes(xml_path: Path, use_name_wo_diacritics: bool = True):
    """Yield LocodeRecord for every <LOCODEFinalDirectory> with a <Location>."""
    primary, fallback = (
        ("NameWoDiacritics", "Name")
        if use_name_wo_diacritics
        else ("Name", "NameWoDiacritics")
    )
    count = 0
    for _event, elem in ET.iterparse(xml_path, events=("end",)):
        if elem.tag != "LOCODEFinalDirectory":
            continue
        location = (elem.findtext("Location") or "").strip()
        if not location:
            elem.clear()
            continue
        country = (elem.findtext("Country") or "").strip()
        name = (elem.findtext(primary) or "").strip()
        if not name:
            name = (elem.findtext(fallback) or "").strip()
        subdivision = (elem.findtext("Subdivision") or "").strip()
        elem.clear()
        if not country or not name:
            continue
        count += 1
        yield LocodeRecord(
            country=country.upper(),
            location=location.upper(),
            name=name,
            subdivision=subdivision.upper(),
        )
    log(f"[xml] {count} locations parsed")


def _strip_diacritics(text: str) -> str:
    """Return *text* with combining diacritical marks removed."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def format_entry(
    rec: LocodeRecord,
    countries: dict[str, str],
    subdivisions: dict[tuple[str, str], str],
    strip_diacritics: bool = False,
) -> tuple[str, str]:
    code = f"{rec.country}-{rec.location}"
    country_name = countries.get(rec.country, rec.country)
    parts = [rec.name]
    if rec.subdivision:
        sub_name = subdivisions.get((rec.country, rec.subdivision), rec.subdivision)
        if strip_diacritics:
            sub_name = _strip_diacritics(sub_name)
        parts.append(sub_name)
    parts.append(country_name)
    label = f"{code} ({', '.join(parts)})"
    return code, label


HEADER = (
    "# LOCODE identifiers defined the UNECE\n"
    "# Source: https://unece.org/trade/cefact/unlocode-code-list-country-and-territory\n"
    "# Release: {source}\n"
    "# Generated: {generated} by unlocodegen.py - do not edit manually.\n"
)


def write_module(
    entries: list[tuple[str, str]], output_path: Path, source: str
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    entries_sorted = sorted(set(entries), key=lambda e: e[0])
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with output_path.open("w", encoding="utf-8") as fh:
        fh.write(HEADER.format(source=source, generated=generated))
        fh.write("UN_LOCODE = (\n")
        for code, label in entries_sorted:
            fh.write(f"    ({code!r}, {label!r}),\n")
        fh.write(")\n")
    log(f"[out] {len(entries_sorted)} entries -> {output_path}")


def main() -> int:
    cfg = load_config()
    ensure_zip(cfg.source, cfg.zip_path)
    with tempfile.TemporaryDirectory(prefix="unlocodegen-") as tmp:
        root = extract_zip(cfg.zip_path, Path(tmp))
        xml_path = root / cfg.input_relpath
        sub_path = root / cfg.subdivisions_relpath
        if not xml_path.exists():
            raise FileNotFoundError(f"XML not found in archive: {xml_path}")
        if not sub_path.exists():
            raise FileNotFoundError(f"Subdivisions CSV not found: {sub_path}")
        countries = load_countries(cfg)
        subdivisions = load_subdivisions(sub_path)
        entries = [
            format_entry(rec, countries, subdivisions, cfg.use_name_wo_diacritics)
            for rec in parse_locodes(xml_path, cfg.use_name_wo_diacritics)
        ]
    write_module(entries, cfg.output_path, cfg.source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
