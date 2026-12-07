#!/usr/bin/env python3
"""Validate the browser-generated Nxnative source manifest.

This validates manifest structure and client-reported metadata only. It does not
verify file bytes, package signatures, title IDs, or Nintendo package integrity.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import PurePosixPath
from typing import Any

PACKAGE_TYPES = {
    ".nsp": "NSP package",
    ".xci": "XCI package",
    ".nsz": "NSZ package",
    ".xcz": "XCZ package",
    ".nup": "NUP container",
}
ARCHIVE_SUFFIXES = {".zip", ".7z", ".rar"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$", re.IGNORECASE)


class ManifestError(ValueError):
    """The source manifest is malformed or unsafe to process."""


def validate_manifest(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or isinstance(data.get("schema"), bool) or data.get("schema") != 1:
        raise ManifestError("schema must be 1")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise ManifestError("files must be a non-empty array")
    if len(files) > 100:
        raise ManifestError("at most 100 files may be listed")

    normalized = []
    names: set[str] = set()
    package_count = 0
    archive_count = 0
    total_bytes = 0

    for index, item in enumerate(files):
        prefix = f"files[{index}]"
        if not isinstance(item, dict):
            raise ManifestError(f"{prefix} must be an object")
        name = item.get("name")
        if not isinstance(name, str) or not name or len(name) > 255:
            raise ManifestError(f"{prefix}.name must be 1–255 characters")
        if name in {".", ".."} or "/" in name or "\\" in name or PurePosixPath(name).name != name:
            raise ManifestError(f"{prefix}.name must be a plain filename")
        if any(ord(char) < 32 or ord(char) == 127 for char in name):
            raise ManifestError(f"{prefix}.name must not contain control characters")
        if name != unicodedata.normalize("NFC", name):
            raise ManifestError(f"{prefix}.name must use Unicode NFC normalization")
        if name.endswith((" ", ".")):
            raise ManifestError(f"{prefix}.name must not end with a space or dot")
        folded = unicodedata.normalize("NFC", name).casefold()
        if folded in names:
            raise ManifestError(f"duplicate filename: {name}")
        names.add(folded)

        size = item.get("size_bytes")
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise ManifestError(f"{prefix}.size_bytes must be a positive integer")
        digest = item.get("sha256")
        if digest is not None and (
            not isinstance(digest, str) or not SHA256_RE.fullmatch(digest)
        ):
            raise ManifestError(f"{prefix}.sha256 must be null or 64 hexadecimal characters")
        if digest is None and item.get("hash_status") != "pending_server_verification":
            raise ManifestError(f"{prefix}.hash_status must confirm server verification is pending")

        suffix = PurePosixPath(name).suffix.lower()
        if suffix in PACKAGE_TYPES:
            category = "package"
            package_count += 1
        elif suffix in ARCHIVE_SUFFIXES:
            category = "archive_requires_extraction"
            archive_count += 1
        else:
            raise ManifestError(f"unsupported source extension: {suffix or '(none)'}")

        total_bytes += size
        normalized.append({
            "name": name,
            "size_bytes": size,
            "sha256": digest.lower() if digest else None,
            "category": category,
        })

    return {
        "schema": 1,
        "valid": True,
        "metadata_trust": "client_reported_unverified",
        "integrity_verified": False,
        "integrity_note": "The receiving service must hash the uploaded bytes before accepting them.",
        "file_count": len(normalized),
        "package_count": package_count,
        "archive_count": archive_count,
        "total_bytes": total_bytes,
        "ready_for_upload_verification": package_count > 0,
        "ready_for_survey": False,
        "next_gate": (
            "re-hash uploaded bytes, inspect package metadata, then run survey"
            if package_count else
            "extract the archive in an isolated workspace and inventory its contents"
        ),
        "files": normalized,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="path to nxnative-source-manifest.json")
    parser.add_argument("-o", "--output", help="write normalized report to this path")
    args = parser.parse_args()
    try:
        with open(args.manifest, encoding="utf-8") as source:
            report = validate_manifest(json.load(source))
    except (OSError, json.JSONDecodeError, ManifestError) as exc:
        print(f"manifest rejected: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as target:
            target.write(rendered)
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
