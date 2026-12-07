#!/usr/bin/env python3
"""Fail when the v3 API reference drifts from openapi-v3.yaml.

Checks that every operation in the spec has a sidebar entry in docs.json
and a plain-English title in adjust-openapi-v3.py, that every sidebar entry
names an operation the spec still has, and that every /v3/reference/ link in
the guides points at a page that exists. Run after adjust-openapi-v3.py.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
METHODS = ("get", "post", "put", "patch", "delete")


def load_titles() -> dict[str, str]:
    spec = importlib.util.spec_from_file_location(
        "adjust", ROOT / "scripts" / "adjust-openapi-v3.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TITLES


def v3_nav_entries(nav: object, inside_v3: bool = False) -> set[str]:
    found: set[str] = set()
    if isinstance(nav, dict):
        inside = inside_v3 or nav.get("openapi") == "openapi-v3.yaml"
        for value in nav.values():
            found |= v3_nav_entries(value, inside)
    elif isinstance(nav, list):
        for value in nav:
            found |= v3_nav_entries(value, inside_v3)
    elif isinstance(nav, str) and inside_v3 and nav.split(" ")[0].lower() in METHODS:
        found.add(nav)
    return found


def main() -> int:
    spec = yaml.safe_load((ROOT / "openapi-v3.yaml").read_text())
    ops: dict[str, str] = {}
    hrefs: set[str] = set()
    for path, methods in spec["paths"].items():
        for method in METHODS:
            op = methods.get(method)
            if op:
                ops[f"{method.upper()} {path}"] = op["operationId"]
                hrefs.add(op.get("x-mint", {}).get("href", ""))

    nav = v3_nav_entries(json.loads((ROOT / "docs.json").read_text())["navigation"])
    titles = load_titles()
    problems: list[str] = []
    for entry, op_id in sorted(ops.items()):
        if entry not in nav:
            problems.append(f"not in the docs.json sidebar: {entry} ({op_id})")
        if op_id not in titles:
            problems.append(f"no title in adjust-openapi-v3.py TITLES: {op_id}")
    for entry in sorted(nav - ops.keys()):
        problems.append(f"sidebar entry the spec no longer has: {entry}")
    for page in sorted(ROOT.glob("**/*.mdx")):
        for link in re.findall(r"/v3/reference/[a-z0-9-]+", page.read_text()):
            if link not in hrefs:
                problems.append(f"broken link in {page.relative_to(ROOT)}: {link}")

    if problems:
        print("\n".join(problems))
        print(f"\n{len(problems)} problem(s): the v3 docs are out of sync with the spec.")
        return 1
    print(f"v3 docs in sync: {len(ops)} operations, all in the sidebar and titled.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
