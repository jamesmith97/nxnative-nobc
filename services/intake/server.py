#!/usr/bin/env python3
"""Authenticated streaming upload API. Never runs survey or builds an IPA."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from validate_source_manifest import ManifestError, validate_manifest

ROOT = Path(os.environ.get("NXNATIVE_UPLOAD_DIR", "/data/uploads")).resolve()
TOKEN = os.environ.get("NXNATIVE_UPLOAD_TOKEN", "")
ORIGINS = {s.strip() for s in os.environ.get("NXNATIVE_ALLOWED_ORIGINS", "").split(",") if s.strip()}
MAX_FILE = int(os.environ.get("NXNATIVE_MAX_FILE_BYTES", str(80 * 1024**3)))
MAX_TOTAL = int(os.environ.get("NXNATIVE_MAX_TOTAL_BYTES", str(100 * 1024**3)))
CHUNK = int(os.environ.get("NXNATIVE_CHUNK_BYTES", str(16 * 1024**2)))
TTL = int(os.environ.get("NXNATIVE_UPLOAD_TTL_SECONDS", str(86400)))
MAX_ACTIVE_UPLOADS = int(os.environ.get("NXNATIVE_MAX_ACTIVE_UPLOADS", "3"))
MIN_FREE_BYTES = int(os.environ.get("NXNATIVE_MIN_FREE_BYTES", str(2 * 1024**3)))
ID = re.compile(r"^[a-f0-9]{32}$")
LOCK = threading.RLock()
ACTIVE_WRITES: dict[str, int] = {}


def respond(h: BaseHTTPRequestHandler, status: int, data: dict[str, Any]) -> None:
    body = json.dumps(data, ensure_ascii=False).encode()
    h.send_response(status)
    origin = h.headers.get("Origin")
    if origin and origin in ORIGINS:
        h.send_header("Access-Control-Allow-Origin", origin)
        h.send_header("Vary", "Origin")
    h.send_header("Content-Type", "application/json; charset=utf-8")
    h.send_header("Cache-Control", "no-store")
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


def folder_for(upload_id: str) -> Path:
    if not ID.fullmatch(upload_id):
        raise ValueError("invalid upload id")
    path = (ROOT / upload_id).resolve()
    if path.parent != ROOT:
        raise ValueError("invalid upload path")
    return path


def read_state(folder: Path) -> dict[str, Any]:
    return json.loads((folder / "state.json").read_text(encoding="utf-8"))


def save_state(folder: Path, state: dict[str, Any]) -> None:
    state_path = folder / "state.json"
    if state_path.exists():
        state["updated_at"] = time.time()
    else:
        state.setdefault("updated_at", state.get("created_at", time.time()))
    tmp = folder / "state.tmp"
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    tmp.replace(folder / "state.json")


def cleanup_expired(now: float | None = None) -> int:
    if now is None:
        now = time.time()
    ROOT.mkdir(parents=True, exist_ok=True)
    removed = 0
    with LOCK:
        for folder in ROOT.iterdir():
            if folder.is_dir() and ID.fullmatch(folder.name):
                try:
                    if folder.name in ACTIVE_WRITES:
                        continue
                    state = read_state(folder)
                    if now - state.get("updated_at", state["created_at"]) > TTL:
                        shutil.rmtree(folder)
                        removed += 1
                except (OSError, KeyError, ValueError, json.JSONDecodeError):
                    continue
    return removed


class Handler(BaseHTTPRequestHandler):
    server_version = "NxnativeIntake/1"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Never log request bodies, authorization headers, or local file contents.
        super().log_message(fmt, *args)

    def authorized(self) -> bool:
        origin = self.headers.get("Origin")
        if origin and origin not in ORIGINS:
            respond(self, 403, {"error": "origin_not_allowed"})
            return False
        supplied = self.headers.get("Authorization", "")
        if not TOKEN or not secrets.compare_digest(supplied, "Bearer " + TOKEN):
            respond(self, 401, {"error": "unauthorized"})
            return False
        return True

    def do_OPTIONS(self) -> None:
        origin = self.headers.get("Origin", "")
        if origin not in ORIGINS:
            respond(self, 403, {"error": "origin_not_allowed"})
            return
        allowed_methods = ("GET", "POST", "PUT", "OPTIONS")
        allowed_method_set = set(allowed_methods)
        requested_method = self.headers.get("Access-Control-Request-Method", "").upper()
        if requested_method and requested_method not in allowed_method_set:
            respond(self, 403, {"error": "preflight_method_not_allowed"})
            return
        allowed_headers = {"authorization", "content-type", "content-range"}
        requested_headers = {
            value.strip().lower()
            for value in self.headers.get("Access-Control-Request-Headers", "").split(",")
            if value.strip()
        }
        if not requested_headers.issubset(allowed_headers):
            respond(self, 403, {"error": "preflight_header_not_allowed"})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", ", ".join(allowed_methods))
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Content-Range")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Vary", "Origin")
        self.end_headers()

    def do_GET(self) -> None:
        if not self.authorized():
            return
        if urlparse(self.path).path == "/health":
            respond(self, 200, {"ok": True, "service": "nxnative-intake", "build_enabled": False})
        else:
            respond(self, 404, {"error": "not_found"})

    def do_POST(self) -> None:
        if not self.authorized():
            return
        route = urlparse(self.path).path
        if route == "/v1/uploads":
            self.create_upload()
        elif re.fullmatch(r"/v1/uploads/[a-f0-9]{32}/finalize", route):
            self.finalize_upload(route.split("/")[-2])
        else:
            respond(self, 404, {"error": "not_found"})

    def create_upload(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "-1"))
            if length < 0 or length > 2 * 1024 * 1024:
                raise ValueError("manifest body too large")
            manifest = validate_manifest(json.loads(self.rfile.read(length)))
            if manifest["total_bytes"] > MAX_TOTAL:
                raise ValueError("upload exceeds configured total limit")
            if any(item["size_bytes"] > MAX_FILE for item in manifest["files"]):
                raise ValueError("file exceeds configured limit")
        except (ValueError, ManifestError, json.JSONDecodeError) as exc:
            respond(self, 400, {"error": "invalid_manifest", "detail": str(exc)})
            return
        ROOT.mkdir(parents=True, exist_ok=True)
        # Reclaim expired sessions before enforcing active-session and disk quotas.
        cleanup_expired()
        upload_id = secrets.token_hex(16)
        folder = folder_for(upload_id)
        with LOCK:
            active = 0
            for existing in ROOT.iterdir():
                if not existing.is_dir() or not ID.fullmatch(existing.name):
                    continue
                try:
                    if read_state(existing).get("status") == "uploading":
                        active += 1
                except (OSError, ValueError, KeyError, json.JSONDecodeError):
                    # Corrupt state is not counted as a valid active session.
                    continue
            if active >= MAX_ACTIVE_UPLOADS:
                respond(self, 429, {"error": "active_upload_limit_reached"})
                return
            free_bytes = shutil.disk_usage(ROOT).free
            if manifest["total_bytes"] + MIN_FREE_BYTES > free_bytes:
                respond(self, 507, {"error": "insufficient_storage_reserve"})
                return
            folder.mkdir(mode=0o700)
            save_state(folder, {
                "schema": 1, "upload_id": upload_id, "created_at": time.time(),
                "status": "uploading", "manifest": manifest,
                "files": [{"received": 0, "complete": False, "sha256": None} for _ in manifest["files"]],
            })
        respond(self, 201, {
            "upload_id": upload_id, "chunk_bytes": CHUNK, "expires_in_seconds": TTL,
            "upload_url_template": "/v1/uploads/" + upload_id + "/files/{index}",
            "finalize_url": "/v1/uploads/" + upload_id + "/finalize",
            "build_enabled": False,
        })

    def do_PUT(self) -> None:
        if not self.authorized():
            return
        match = re.fullmatch(r"/v1/uploads/([a-f0-9]{32})/files/([0-9]{1,3})", urlparse(self.path).path)
        if not match:
            respond(self, 404, {"error": "not_found"})
            return
        upload_id, raw_index = match.groups()
        write_registered = False
        temp: Path | None = None
        try:
            # Protect an in-flight chunk from expiry cleanup while its body is
            # streamed outside LOCK. The service is intentionally single-process.
            with LOCK:
                folder = folder_for(upload_id)
                state = read_state(folder)
                if state["status"] != "uploading":
                    raise ValueError("upload is not writable")
                index = int(raw_index)
                if index >= len(state["manifest"]["files"]):
                    raise ValueError("file index is outside the upload manifest")
                ACTIVE_WRITES[upload_id] = ACTIVE_WRITES.get(upload_id, 0) + 1
                write_registered = True
            start, end, total = self.parse_range()
            count = end - start + 1
            if count <= 0 or count > CHUNK or int(self.headers.get("Content-Length", "-1")) != count:
                raise ValueError("invalid chunk length")
            # Receive into a temporary chunk first; incomplete requests never advance the offset.
            temp = folder / ("chunk-" + secrets.token_hex(8) + ".tmp")
            remaining = count
            with temp.open("xb") as output:
                while remaining:
                    block = self.rfile.read(min(1024 * 1024, remaining))
                    if not block:
                        raise ValueError("incomplete chunk body")
                    output.write(block)
                    remaining -= len(block)
            with LOCK:
                folder = folder_for(upload_id)
                state = read_state(folder)
                if state["status"] != "uploading":
                    raise ValueError("upload is not writable")
                index = int(raw_index)
                item = state["manifest"]["files"][index]
                progress = state["files"][index]
                if progress["complete"] or start != progress["received"] or total != item["size_bytes"] or end >= total:
                    raise ValueError("Content-Range does not match expected offset and size")
                part = folder / ("file-" + str(index) + ".part")
                # Recover safely if the process crashed after appending bytes but
                # before atomically saving state.json: only acknowledged bytes count.
                actual_size = part.stat().st_size if part.exists() else 0
                acknowledged = progress["received"]
                if actual_size < acknowledged:
                    raise ValueError("stored file is shorter than acknowledged offset")
                if actual_size > acknowledged:
                    with part.open("r+b") as recovery:
                        recovery.truncate(acknowledged)
                with part.open("ab") as output, temp.open("rb") as source:
                    shutil.copyfileobj(source, output, 1024 * 1024)
                progress["received"] += count
                progress["complete"] = progress["received"] == item["size_bytes"]
                save_state(folder, state)
            temp.unlink(missing_ok=True)
            respond(self, 200, {"received_bytes": progress["received"], "complete": progress["complete"]})
        except (OSError, ValueError, KeyError, IndexError, json.JSONDecodeError) as exc:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass
            respond(self, 400, {"error": "chunk_rejected", "detail": str(exc)})
        finally:
            if write_registered:
                with LOCK:
                    remaining_writes = ACTIVE_WRITES.get(upload_id, 0) - 1
                    if remaining_writes > 0:
                        ACTIVE_WRITES[upload_id] = remaining_writes
                    else:
                        ACTIVE_WRITES.pop(upload_id, None)

    def parse_range(self) -> tuple[int, int, int]:
        match = re.fullmatch(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)", self.headers.get("Content-Range", ""))
        if not match:
            raise ValueError("Content-Range is required")
        return tuple(map(int, match.groups()))

    def finalize_upload(self, upload_id: str) -> None:
        try:
            folder = folder_for(upload_id)
            with LOCK:
                state = read_state(folder)
                if state["status"] != "uploading":
                    raise ValueError("upload is not awaiting finalization")
                if not all(item["complete"] for item in state["files"]):
                    raise ValueError("one or more files are incomplete")
                verified = []
                for index, expected in enumerate(state["manifest"]["files"]):
                    digest = hashlib.sha256()
                    path = folder / ("file-" + str(index) + ".part")
                    size = 0
                    with path.open("rb") as source:
                        while block := source.read(8 * 1024 * 1024):
                            digest.update(block)
                            size += len(block)
                    actual = digest.hexdigest()
                    if size != expected["size_bytes"]:
                        raise ValueError("uploaded byte count mismatch")
                    if expected["sha256"] and actual != expected["sha256"]:
                        raise ValueError("uploaded SHA-256 mismatch")
                    verified.append({"role": expected["role"], "name": expected["name"], "size_bytes": size, "sha256": actual})
                state["status"] = "integrity_verified"
                state["verified_files"] = verified
                state["finalized_at"] = time.time()
                save_state(folder, state)
            respond(self, 200, {
                "upload_id": upload_id, "status": "integrity_verified",
                "integrity_verified": True, "ready_for_survey": False,
                "next_gate": "inspect package metadata and classify base/update/DLC before survey",
                "files": verified, "build_enabled": False,
            })
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            respond(self, 400, {"error": "finalize_rejected", "detail": str(exc)})


def main() -> None:
    if os.environ.get("NXNATIVE_CLEANUP_ONLY") == "1":
        print(json.dumps({"removed_expired_uploads": cleanup_expired()}))
        return
    if not TOKEN or len(TOKEN) < 32:
        raise SystemExit("Set NXNATIVE_UPLOAD_TOKEN to a random secret of at least 32 characters")
    if not ORIGINS:
        raise SystemExit("Set NXNATIVE_ALLOWED_ORIGINS to exact trusted web origins")
    if CHUNK < 1024 * 1024 or CHUNK > 64 * 1024**2:
        raise SystemExit("NXNATIVE_CHUNK_BYTES must be between 1 MiB and 64 MiB")
    ROOT.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()
