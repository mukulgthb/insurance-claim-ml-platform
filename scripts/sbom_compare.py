"""Compare each derivative SBOM against the base SBOM (CycloneDX JSON)."""
import json
from urllib.parse import unquote

def load(path):
    pkgs = {}
    for c in json.load(open(path))["components"]:
        purl = c.get("purl")
        if not purl:
            continue
        body = unquote(purl.split("?")[0])          # pkg:eco/ns/name@version
        eco = body.split(":")[1].split("/")[0]
        name, _, version = body.rsplit("/", 1)[1].partition("@")
        pkgs[(eco, name)] = version
    return pkgs

base = load("docs/week5/security/sbom/base.cdx.json")
for label in ("lab", "claims"):
    other = load(f"docs/week5/security/sbom/{label}.cdx.json")
    inherited = [k for k, v in other.items() if base.get(k) == v]
    added = sorted(k for k in other if k not in base)
    changed = sorted(k for k in other if k in base and base[k] != other[k])
    print(f"{label}: inherited={len(inherited)} added={len(added)} changed={len(changed)}")
    for k in changed:
        print("  changed", k, base[k], "->", other[k])
    for k in added:
        print("  added  ", k[0], k[1], other[k])
