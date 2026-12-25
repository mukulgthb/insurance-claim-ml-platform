"""Summarise Trivy JSON reports: counts by type, severity and fix availability."""
import json, collections

import sys
for name in (sys.argv[1:] or ("base", "lab", "claims")):
    d = json.load(open(f"docs/week5/security/scans/{name}.trivy.json"))
    c = collections.Counter()
    fixable = []
    for r in d["Results"]:
        for v in r.get("Vulnerabilities", []):
            has_fix = bool(v.get("FixedVersion"))
            c[(r["Type"], v["Severity"], "fix" if has_fix else "no fix")] += 1
            if has_fix:
                fixable.append((v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"], v["FixedVersion"], v["Severity"]))
    print(f"== {name}: total {sum(c.values())}")
    for k, n in sorted(c.items()):
        print("  ", n, k)
    for f in sorted(set(fixable)):
        print("   fixable:", *f)
