"""Compare a candidate CycloneDX SBOM against a baseline, package by package.

Usage: python3 scripts/sbom_compare.py BASELINE.json CANDIDATE.json
Reports packages that are inherited unchanged, added, removed or changed.
"""
import json
import sys
from urllib.parse import unquote


def load(path):
    """Return {(ecosystem, name): version} for every component with a purl."""
    doc = json.load(open(path))
    packages = {}
    for c in doc["components"]:
        purl = c.get("purl")
        if not purl:
            continue                      # file components carry no purl
        body = unquote(purl.split("?")[0])        # pkg:eco/ns/name@version
        eco = body.split(":")[1].split("/")[0]
        name, _, version = body.rsplit("/", 1)[1].partition("@")
        packages[(eco, name)] = version
    return packages


def main(argv):
    if len(argv) != 3:
        print("usage: sbom_compare.py BASELINE.json CANDIDATE.json")
        return 2

    base = load(argv[1])
    cand = load(argv[2])

    inherited = [k for k, v in cand.items() if base.get(k) == v]
    added = sorted(k for k in cand if k not in base)
    removed = sorted(k for k in base if k not in cand)
    changed = sorted(k for k in cand if k in base and base[k] != cand[k])

    print(f"baseline  {argv[1]}: {len(base)} packages")
    print(f"candidate {argv[2]}: {len(cand)} packages")
    print(f"inherited={len(inherited)} added={len(added)} removed={len(removed)} changed={len(changed)}")
    for k in changed:
        print(f"  changed  {k[0]}/{k[1]}  {base[k]} -> {cand[k]}")
    for k in added:
        print(f"  added    {k[0]}/{k[1]}  {cand[k]}")
    for k in removed:
        print(f"  removed  {k[0]}/{k[1]}  {base[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
