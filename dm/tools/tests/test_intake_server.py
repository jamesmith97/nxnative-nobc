import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["NXNATIVE_UPLOAD_DIR"] = tempfile.mkdtemp(prefix="nxnative-intake-test-")
os.environ["NXNATIVE_UPLOAD_TOKEN"] = "test-token-that-is-long-enough-for-unit-tests"
os.environ["NXNATIVE_ALLOWED_ORIGINS"] = "https://example.test"
SPEC = importlib.util.spec_from_file_location("nxnative_intake_server", ROOT / "services" / "intake" / "server.py")
assert SPEC and SPEC.loader
SERVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SERVER)


class IntakeApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), SERVER.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:" + str(cls.httpd.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=2)

    def request(self, path, data=None, method=None, headers=None):
        values = {"Authorization": "Bearer " + SERVER.TOKEN, "Origin": "https://example.test"}
        values.update(headers or {})
        req = Request(self.base + path, data=data, headers=values, method=method)
        with urlopen(req, timeout=5) as response:
            return response.status, json.loads(response.read())

    def test_upload_is_streamed_and_verified_from_disk(self):
        payload = b"nxnative-streaming-upload-test"
        digest = hashlib.sha256(payload).hexdigest()
        manifest = {
            "schema": 1,
            "files": [{
                "name": "one-piece.nsp",
                "size_bytes": len(payload),
                "sha256": None,
                "hash_status": "pending_server_verification",
            }],
        }
        _, created = self.request("/v1/uploads", json.dumps(manifest).encode(), "POST",
                                  {"Content-Type": "application/json"})
        upload_id = created["upload_id"]
        _, chunk = self.request(
            "/v1/uploads/" + upload_id + "/files/0",
            payload,
            "PUT",
            {"Content-Range": "bytes 0-" + str(len(payload) - 1) + "/" + str(len(payload))},
        )
        self.assertTrue(chunk["complete"])
        _, result = self.request("/v1/uploads/" + upload_id + "/finalize", b"{}", "POST",
                                 {"Content-Type": "application/json"})
        self.assertTrue(result["integrity_verified"])
        self.assertFalse(result["ready_for_survey"])
        self.assertFalse(result["build_enabled"])
        self.assertEqual(result["files"][0]["sha256"], digest)

    def test_recovers_unacknowledged_bytes_after_crash(self):
        payload = b"recovery-test-payload"
        manifest = {
            "schema": 1,
            "files": [{
                "name": "one-piece.nsp",
                "size_bytes": len(payload),
                "sha256": None,
                "hash_status": "pending_server_verification",
            }],
        }
        _, created = self.request("/v1/uploads", json.dumps(manifest).encode(), "POST",
                                  {"Content-Type": "application/json"})
        upload_id = created["upload_id"]
        folder = SERVER.folder_for(upload_id)
        # Simulate a crash after writing data but before saving the acknowledged offset.
        (folder / "file-0.part").write_bytes(b"unacknowledged-stale-bytes")
        _, chunk = self.request(
            "/v1/uploads/" + upload_id + "/files/0",
            payload,
            "PUT",
            {"Content-Range": "bytes 0-" + str(len(payload) - 1) + "/" + str(len(payload))},
        )
        self.assertTrue(chunk["complete"])
        _, result = self.request("/v1/uploads/" + upload_id + "/finalize", b"{}",
                                 "POST", {"Content-Type": "application/json"})
        self.assertEqual(result["files"][0]["sha256"], hashlib.sha256(payload).hexdigest())

    def test_rejects_new_session_when_active_limit_is_reached(self):
        manifest = {"schema": 1, "files": [{
            "name": "one-piece.nsp", "size_bytes": 1, "sha256": None,
            "hash_status": "pending_server_verification",
        }]}
        previous = getattr(SERVER, "MAX_ACTIVE_UPLOADS")
        setattr(SERVER, "MAX_ACTIVE_UPLOADS", 0)
        try:
            req = Request(
                self.base + "/v1/uploads",
                data=json.dumps(manifest).encode(),
                headers={
                    "Authorization": "Bearer " + SERVER.TOKEN,
                    "Origin": "https://example.test",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with self.assertRaises(HTTPError) as caught:
                urlopen(req, timeout=5)
            self.assertEqual(caught.exception.code, 429)
        finally:
            setattr(SERVER, "MAX_ACTIVE_UPLOADS", previous)

    def test_rejects_session_without_storage_reserve(self):
        manifest = {"schema": 1, "files": [{
            "name": "one-piece.nsp", "size_bytes": 1, "sha256": None,
            "hash_status": "pending_server_verification",
        }]}
        previous = getattr(SERVER, "MIN_FREE_BYTES")
        setattr(SERVER, "MIN_FREE_BYTES", 2**80)
        try:
            req = Request(
                self.base + "/v1/uploads",
                data=json.dumps(manifest).encode(),
                headers={
                    "Authorization": "Bearer " + SERVER.TOKEN,
                    "Origin": "https://example.test",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with self.assertRaises(HTTPError) as caught:
                urlopen(req, timeout=5)
            self.assertEqual(caught.exception.code, 507)
        finally:
            setattr(SERVER, "MIN_FREE_BYTES", previous)

    def test_rejects_wrong_origin(self):
        req = Request(self.base + "/health", headers={
            "Authorization": "Bearer " + SERVER.TOKEN,
            "Origin": "https://attacker.invalid",
        })
        with self.assertRaises(HTTPError):
            urlopen(req, timeout=5)


    def test_rejects_hash_mismatch_at_finalize(self):
        payload = b"tampered-game-data"
        manifest = {
            "schema": 1,
            "files": [{
                "name": "one-piece.nsp",
                "size_bytes": len(payload),
                "sha256": "0" * 64,
            }],
        }
        _, created = self.request("/v1/uploads", json.dumps(manifest).encode(), "POST",
                                  {"Content-Type": "application/json"})
        upload_id = created["upload_id"]
        _, chunk = self.request(
            "/v1/uploads/" + upload_id + "/files/0",
            payload,
            "PUT",
            {"Content-Range": "bytes 0-" + str(len(payload) - 1) + "/" + str(len(payload))},
        )
        self.assertTrue(chunk["complete"])
        with self.assertRaises(HTTPError):
            self.request("/v1/uploads/" + upload_id + "/finalize", b"{}", "POST",
                         {"Content-Type": "application/json"})

    def test_rejects_finalize_before_all_files_arrive(self):
        manifest = {
            "schema": 1,
            "files": [{
                "name": "one-piece.nsp",
                "size_bytes": 64,
                "sha256": None,
                "hash_status": "pending_server_verification",
            }],
        }
        _, created = self.request("/v1/uploads", json.dumps(manifest).encode(), "POST",
                                  {"Content-Type": "application/json"})
        with self.assertRaises(HTTPError):
            self.request("/v1/uploads/" + created["upload_id"] + "/finalize",
                         b"{}", "POST", {"Content-Type": "application/json"})


if __name__ == "__main__":
    unittest.main()
