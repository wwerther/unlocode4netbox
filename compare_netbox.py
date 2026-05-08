#!/usr/bin/env python3
"""Compare the generated un_locode.py with the upstream NetBox file.

Downloads `netbox_unlocode` from the URL configured in config.toml, parses
both modules and prints a unified diff of the (code, label) tuples.

Usage: python compare_netbox.py
"""

from __future__ import annotations

import ast
import sys
import urllib.request
from pathlib import Path

from unlocodegen import load_config, log

REPO_ROOT = Path(__file__).resolve().parent
CACHE_PATH = REPO_ROOT / "download" / "netbox_un_locode.py"


def fetch_netbox(url: str, cache: Path) -> str:
    cache.parent.mkdir(parents=True, exist_ok=True)
    log(f"[netbox] fetch {url}")
    with urllib.request.urlopen(url) as resp:
        text = resp.read().decode("utf-8")
    cache.write_text(text, encoding="utf-8")
    return text


def extract_tuples(source: str, origin: str) -> list[tuple[str, str]]:
    """Parse a Python module and return its UN_LOCODE tuple as a list."""
    tree = ast.parse(source, filename=origin)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "UN_LOCODE" for t in node.targets
        ):
            value = ast.literal_eval(node.value)
            return [tuple(item) for item in value]
    raise RuntimeError(f"UN_LOCODE not found in {origin}")


def render(entries: list[tuple[str, str]]) -> list[str]:
    return [f"{code}\t{label}" for code, label in entries]


def main() -> int:
    cfg_data = _raw_config()
    netbox_url = cfg_data.get("netbox_unlocode")
    if not netbox_url:
        print("config.toml is missing 'netbox_unlocode'", file=sys.stderr)
        return 2

    cfg = load_config()
    if not cfg.output_path.exists():
        print(
            f"Generated module not found: {cfg.output_path}\n"
            "Run `python unlocodegen.py` first.",
            file=sys.stderr,
        )
        return 2

    netbox_src = fetch_netbox(netbox_url, CACHE_PATH)
    netbox = extract_tuples(netbox_src, str(CACHE_PATH))
    ours = extract_tuples(cfg.output_path.read_text(encoding="utf-8"),
                          str(cfg.output_path))

    netbox_map = dict(netbox)
    ours_map = dict(ours)

    netbox_codes = set(netbox_map)
    ours_codes = set(ours_map)

    only_netbox = sorted(netbox_codes - ours_codes)
    only_ours = sorted(ours_codes - netbox_codes)
    changed = sorted(
        c for c in netbox_codes & ours_codes if netbox_map[c] != ours_map[c]
    )

    print(f"Upstream entries (NetBox): {len(netbox)}")
    print(f"Generated entries:        {len(ours)}")
    print(f"Removed (only in NetBox): {len(only_netbox)}")
    print(f"Added   (only in build):  {len(only_ours)}")
    print(f"Changed labels:           {len(changed)}")
    print()

    if only_netbox:
        print("--- Only in NetBox ---")
        for code in only_netbox:
            print(f"- {code}\t{netbox_map[code]}")
        print()
    if only_ours:
        print("--- Only in generated build ---")
        for code in only_ours:
            print(f"+ {code}\t{ours_map[code]}")
        print()
    if changed:
        print("--- Label changed ---")
        for code in changed:
            print(f"- {code}\t{netbox_map[code]}")
            print(f"+ {code}\t{ours_map[code]}")
        print()

    return 0


def _raw_config() -> dict:
    import tomllib

    with (REPO_ROOT / "config.toml").open("rb") as fh:
        return tomllib.load(fh)


if __name__ == "__main__":
    raise SystemExit(main())
