# Base / Update / DLC source manifest

The browser page exports `nxnative-base-update-dlc-manifest.json` (schema 2). Validate it before opening an upload session:

```sh
python3 scripts/validate_source_manifest.py nxnative-base-update-dlc-manifest.json
```

The manifest contains only three component roles:

| Role | Count | Meaning |
|---|---:|---|
| `base` | Exactly 1 | The Base game package |
| `update` | Zero or more | Update packages for version selection |
| `dlc` | Zero or more | DLC packages associated with the Base title |

Each entry must be an NSP, XCI, NSZ or XCZ package and carries its component role, plain filename, positive client-reported size and optional SHA-256. NUP containers and ZIP/7z/RAR archives are intentionally not accepted by this Base / Update / DLC intake contract.

The validator checks manifest structure and filename portability, role counts, supported package extensions, positive sizes, duplicate names and SHA-256 syntax. It labels the client metadata as unverified. It does **not** inspect package bytes, signatures, title IDs, update versions, DLC ownership or package integrity.

**Security boundary:** the browser does not hash multi-gigabyte files in memory. The receiving service must stream-hash every received object and compare its actual size and SHA-256 before accepting it. The manifest alone never authorizes a survey or build, and never handles `prod.keys`.

After byte verification, a trusted host-side package inspector must read the package metadata and confirm that Update and every DLC package belong to the selected Base title before the existing Nxnative survey/profile workflow can proceed. The user's `prod.keys` is a protected extraction prerequisite, not a fourth game component.
