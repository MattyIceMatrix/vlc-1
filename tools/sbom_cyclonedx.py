#!/usr/bin/env python3
"""Write a CycloneDX 1.5 software bill of materials from lockfiles, with no tools installed.

Why. A buyer's auditor asks for an SBOM on day one. The usual generators are extra tools to
install and trust; the facts are already in the lockfiles. This reads them and writes one JSON
document a scanner can consume: every package with its version, licence (as the lockfile or
registry metadata states it), package URL, scope (dev-only tooling is `optional`) and, where the
lockfile carries one, its integrity hash.

Inputs (any combination):
  --cargo-metadata FILE   output of `cargo metadata --format-version 1` (run by the caller)
  --package-lock FILE     an npm package-lock.json (v2 or v3)
  --pyproject FILE        a pyproject.toml, for the Python package itself (stdlib tomllib)
  --name NAME --version V the application the BOM describes
  --out FILE              where to write (default: sbom.cdx.json)

It records what the lockfiles say and nothing else: no network, no guessing of licences.
A package with no licence field is written with licence "NOASSERTION" so the gap is visible.

Blast radius: reads the named files; writes only --out.
"""

import argparse
import base64
import datetime
import json
import sys
import uuid

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None


def lic(expr):
    if not expr:
        return [{"license": {"name": "NOASSERTION"}}]
    expr = str(expr).strip()
    if any(op in expr for op in (" OR ", " AND ", " WITH ", "/")):
        return [{"expression": expr.replace("/", " OR ")}]
    return [{"license": {"id": expr}}] if expr.replace("-", "").replace(".", "").replace("+", "").isalnum() else [{"license": {"name": expr}}]


def from_cargo(path, root_names):
    md = json.load(open(path, encoding="utf-8"))
    out = []
    for p in md.get("packages", []):
        name, ver = p["name"], p["version"]
        own = p.get("source") is None
        comp = {"type": "library", "name": name, "version": ver,
                "purl": f"pkg:cargo/{name}@{ver}", "licenses": lic(p.get("license")),
                "scope": "required"}
        if own:
            comp["description"] = (p.get("description") or "")[:200]
            comp["properties"] = [{"name": "sbom:first-party", "value": "true"}]
            root_names.add(name)
        out.append(comp)
    return out


def from_npm(path):
    lock = json.load(open(path, encoding="utf-8"))
    out = []
    for key, v in (lock.get("packages") or {}).items():
        if not key:
            continue
        name = v.get("name") or key.split("node_modules/")[-1]
        ver = v.get("version", "")
        comp = {"type": "library", "name": name, "version": ver,
                "purl": f"pkg:npm/{name}@{ver}", "licenses": lic(v.get("license")),
                "scope": "optional" if v.get("dev") else "required"}
        integ = v.get("integrity", "")
        if integ.startswith("sha512-"):
            comp["hashes"] = [{"alg": "SHA-512", "content": base64.b64decode(integ[7:]).hex()}]
        elif integ.startswith("sha256-"):
            comp["hashes"] = [{"alg": "SHA-256", "content": base64.b64decode(integ[7:]).hex()}]
        out.append(comp)
    return out


def from_pyproject(path):
    if tomllib is None:
        raise SystemExit("pyproject needs Python 3.11+ (tomllib)")
    d = tomllib.load(open(path, "rb"))
    pr = d.get("project", {})
    deps = pr.get("dependencies") or []
    comps = []
    for spec in deps:
        name = spec.split(";")[0].split("[")[0].split("<")[0].split(">")[0].split("=")[0].split("~")[0].strip()
        comps.append({"type": "library", "name": name, "version": "", "purl": f"pkg:pypi/{name}",
                      "licenses": lic(None), "scope": "required",
                      "properties": [{"name": "sbom:unresolved-spec", "value": spec}]})
    return pr, comps


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cargo-metadata")
    ap.add_argument("--package-lock", action="append", default=[])
    ap.add_argument("--pyproject")
    ap.add_argument("--name")
    ap.add_argument("--version")
    ap.add_argument("--out", default="sbom.cdx.json")
    a = ap.parse_args(argv)
    comps, roots = [], set()
    name, version = a.name, a.version
    if a.pyproject:
        pr, c = from_pyproject(a.pyproject)
        comps += c
        name = name or pr.get("name")
        version = version or pr.get("version")
    if a.cargo_metadata:
        comps += from_cargo(a.cargo_metadata, roots)
    for pl in a.package_lock:
        comps += from_npm(pl)
    if not (a.pyproject or a.cargo_metadata or a.package_lock):
        ap.error("give at least one of --pyproject, --cargo-metadata, --package-lock")
    if not name:
        ap.error("--name is needed when no pyproject names the application")
    bom = {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": f"urn:uuid:{uuid.uuid4()}", "version": 1,
        "metadata": {"timestamp": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                     "component": {"type": "application", "name": name, "version": version or ""},
                     "tools": [{"name": "sbom_cyclonedx.py", "version": "1", "vendor": "vlc-1 (stdlib, reads lockfiles only)"}]},
        "components": comps,
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(bom, f, indent=1, sort_keys=True)
    req = sum(1 for c in comps if c.get("scope") == "required")
    noassert = sum(1 for c in comps if c["licenses"][0].get("license", {}).get("name") == "NOASSERTION")
    print(f"{a.out}: {len(comps)} components ({req} required, {len(comps) - req} dev-only), "
          f"{len(roots)} first-party, {noassert} with no licence stated")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
