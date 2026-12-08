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
            "schema": 2,
            "files": [{
                "role": "base",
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
        self.assertEqual(result["files"][0]["role"], "base")

    def test_streamed_upload_preserves_base_update_and_dlc_roles(self):
        payloads = (b"base-package", b"update-package", b"dlc-package")
        roles = ("base", "update", "dlc")
        manifest = {
            "schema": 2,
            "files": [
                {
                    "role": role,
                    "name": role + ".nsp",
                    "size_bytes": len(payload),
                    "sha256": None,
                    "hash_status": "pending_server_verification",
                }
                for role, payload in zip(roles, payloads)
            ],
        }
        _, created = self.request(
            "/v1/uploads", json.dumps(manifest).encode(), "POST",
            {"Content-Type": "application/json"},
        )
        upload_id = created["upload_id"]
        for index, payload in enumerate(payloads):
            _, chunk = self.request(
                "/v1/uploads/" + upload_id + "/files/" + str(index),
                payload, "PUT",
                {"Content-Range": "bytes 0-" + str(len(payload) - 1) + "/" + str(len(payload))},
            )
            self.assertTrue(chunk["complete"])
        _, result = self.request(
            "/v1/uploads/" + upload_id + "/finalize", b"{}", "POST",
            {"Content-Type": "application/json"},
        )
        self.assertTrue(result["integrity_verified"])
        self.assertEqual([item["role"] for item in result["files"]], list(roles))
        self.assertEqual(
            [item["sha256"] for item in result["files"]],
            [hashlib.sha256(payload).hexdigest() for payload in payloads],
        )
        self.assertFalse(result["ready_for_survey"])
        self.assertFalse(result["build_enabled"])

    def test_recovers_unacknowledged_bytes_after_crash(self):
        payload = b"recovery-test-payload"
        manifest = {
            "schema": 2,
            "files": [{
                "role": "base",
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
        manifest = {"schema": 2, "files": [{
            "role": "base",
                "name": "one-piece.nsp", "size_bytes": 1, "sha256": None,
            "hash_status": "pending_server_verification",
        }]}
        previous = vars(SERVER)["MAX_ACTIVE_UPLOADS"]
        vars(SERVER)["MAX_ACTIVE_UPLOADS"] = 0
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
            vars(SERVER)["MAX_ACTIVE_UPLOADS"] = previous

    def test_create_upload_reclaims_expired_session_before_active_limit_check(self):
        stale = SERVER.folder_for("d" * 32)
        stale.mkdir()
        SERVER.save_state(stale, {
            "created_at": 1,
            "updated_at": 1,
            "status": "uploading",
            "manifest": {"files": []},
            "files": [],
        })
        manifest = {"schema": 2, "files": [{
            "role": "base",
                "name": "one-piece.nsp", "size_bytes": 1, "sha256": None,
            "hash_status": "pending_server_verification",
        }]}
        previous = vars(SERVER)["MAX_ACTIVE_UPLOADS"]
        vars(SERVER)["MAX_ACTIVE_UPLOADS"] = 1
        try:
            _, created = self.request(
                "/v1/uploads", json.dumps(manifest).encode(), "POST",
                {"Content-Type": "application/json"},
            )
            self.assertFalse(stale.exists())
            self.assertTrue(SERVER.folder_for(created["upload_id"]).exists())
        finally:
            vars(SERVER)["MAX_ACTIVE_UPLOADS"] = previous
            if stale.exists():
                import shutil
                shutil.rmtree(stale)

    def test_rejects_session_without_storage_reserve(self):
        manifest = {"schema": 2, "files": [{
            "role": "base",
                "name": "one-piece.nsp", "size_bytes": 1, "sha256": None,
            "hash_status": "pending_server_verification",
        }]}
        previous = vars(SERVER)["MIN_FREE_BYTES"]
        vars(SERVER)["MIN_FREE_BYTES"] = 2**80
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
            vars(SERVER)["MIN_FREE_BYTES"] = previous

    def test_rejects_wrong_origin(self):
        req = Request(self.base + "/health", headers={
            "Authorization": "Bearer " + SERVER.TOKEN,
            "Origin": "https://attacker.invalid",
        })
        with self.assertRaises(HTTPError) as caught:
            urlopen(req, timeout=5)
        self.assertEqual(caught.exception.code, 403)

    def test_allowed_origin_preflight_is_scoped_to_expected_methods_and_headers(self):
        req = Request(self.base + "/v1/uploads", headers={
            "Origin": "https://example.test",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "Authorization, Content-Range",
        }, method="OPTIONS")
        with urlopen(req, timeout=5) as response:
            self.assertEqual(response.status, 204)
            self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), "https://example.test")
            self.assertEqual(response.headers.get("Access-Control-Allow-Methods"), "GET, POST, PUT, OPTIONS")
            self.assertIn("Content-Range", response.headers.get("Access-Control-Allow-Headers", ""))

    def test_rejects_disallowed_origin_preflight(self):
        req = Request(self.base + "/v1/uploads", headers={
            "Origin": "https://attacker.invalid",
            "Access-Control-Request-Method": "PUT",
        }, method="OPTIONS")
        with self.assertRaises(HTTPError) as caught:
            urlopen(req, timeout=5)
        self.assertEqual(caught.exception.code, 403)

    def test_rejects_disallowed_preflight_method(self):
        req = Request(self.base + "/v1/uploads", headers={
            "Origin": "https://example.test",
            "Access-Control-Request-Method": "DELETE",
        }, method="OPTIONS")
        with self.assertRaises(HTTPError) as caught:
            urlopen(req, timeout=5)
        self.assertEqual(caught.exception.code, 403)

    def test_rejects_disallowed_preflight_header(self):
        req = Request(self.base + "/v1/uploads", headers={
            "Origin": "https://example.test",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "Authorization, X-Unexpected-Header",
        }, method="OPTIONS")
        with self.assertRaises(HTTPError) as caught:
            urlopen(req, timeout=5)
        self.assertEqual(caught.exception.code, 403)


    def test_rejects_hash_mismatch_at_finalize(self):
        payload = b"tampered-game-data"
        manifest = {
            "schema": 2,
            "files": [{
                "role": "base",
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
            "schema": 2,
            "files": [{
                "role": "base",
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


    def test_rejects_missing_or_invalid_bearer_token(self):
        for token in ("", "Bearer wrong-token"):
            with self.subTest(token=token):
                req = Request(self.base + "/health", headers={
                    "Authorization": token,
                    "Origin": "https://example.test",
                })
                with self.assertRaises(HTTPError) as caught:
                    urlopen(req, timeout=5)
                self.assertEqual(caught.exception.code, 401)

    def test_rejects_file_index_outside_manifest_before_reading_chunk(self):
        manifest = {"schema": 2, "files": [{
            "role": "base",
                "name": "one-piece.nsp", "size_bytes": 1, "sha256": None,
            "hash_status": "pending_server_verification",
        }]}
        _, created = self.request(
            "/v1/uploads", json.dumps(manifest).encode(), "POST",
            {"Content-Type": "application/json"},
        )
        upload_id = created["upload_id"]
        with self.assertRaises(HTTPError) as caught:
            self.request(
                "/v1/uploads/" + upload_id + "/files/1", b"x", "PUT",
                {"Content-Range": "bytes 0-0/1"},
            )
        self.assertEqual(caught.exception.code, 400)
        folder = SERVER.folder_for(upload_id)
        self.assertEqual(list(folder.glob("chunk-*.tmp")), [])
        self.assertEqual(list(folder.glob("file-*.part")), [])
        self.assertEqual(SERVER.ACTIVE_WRITES.get(upload_id, 0), 0)

    def test_rejects_out_of_order_chunk_without_acknowledging_bytes(self):
        payload = b"range-check"
        manifest = {
            "schema": 2,
            "files": [{
                "role": "base",
                "name": "one-piece.nsp",
                "size_bytes": len(payload),
                "sha256": None,
                "hash_status": "pending_server_verification",
            }],
        }
        _, created = self.request("/v1/uploads", json.dumps(manifest).encode(), "POST",
                                  {"Content-Type": "application/json"})
        upload_id = created["upload_id"]
        with self.assertRaises(HTTPError) as caught:
            self.request(
                "/v1/uploads/" + upload_id + "/files/0",
                payload[:4],
                "PUT",
                {"Content-Range": "bytes 4-7/" + str(len(payload))},
            )
        self.assertEqual(caught.exception.code, 400)
        state = SERVER.read_state(SERVER.folder_for(upload_id))
        self.assertEqual(state["files"][0]["received"], 0)
        self.assertFalse(state["files"][0]["complete"])
        part = SERVER.folder_for(upload_id) / "file-0.part"
        self.assertFalse(part.exists())

    def test_finalized_upload_cannot_be_reopened_or_modified(self):
        payload = b"finalized-source"
        manifest = {
            "schema": 2,
            "files": [{
                "role": "base",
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
        _, finalized = self.request("/v1/uploads/" + upload_id + "/finalize", b"{}", "POST",
                                    {"Content-Type": "application/json"})
        self.assertTrue(finalized["integrity_verified"])
        cases = (
            ("/v1/uploads/" + upload_id + "/finalize", b"{}", "POST", {"Content-Type": "application/json"}),
            ("/v1/uploads/" + upload_id + "/files/0", b"x", "PUT", {"Content-Range": "bytes 0-0/1"}),
        )
        for path, data, method, headers in cases:
            with self.subTest(path=path):
                with self.assertRaises(HTTPError) as caught:
                    self.request(path, data, method, headers)
                self.assertEqual(caught.exception.code, 400)
        state = SERVER.read_state(SERVER.folder_for(upload_id))
        self.assertEqual(state["status"], "integrity_verified")
        self.assertEqual(state["verified_files"][0]["sha256"], hashlib.sha256(payload).hexdigest())


    def test_cleanup_expired_uses_explicit_zero_timestamp(self):
        folder = SERVER.folder_for("a" * 32)
        folder.mkdir()
        SERVER.save_state(folder, {"created_at": 0, "status": "uploading"})
        removed = SERVER.cleanup_expired(now=SERVER.TTL + 1)
        self.assertEqual(removed, 1)
        self.assertFalse(folder.exists())

    def test_cleanup_keeps_unexpired_upload(self):
        folder = SERVER.folder_for("b" * 32)
        folder.mkdir()
        SERVER.save_state(folder, {"created_at": 100, "status": "uploading"})
        removed = SERVER.cleanup_expired(now=100 + SERVER.TTL - 1)
        self.assertEqual(removed, 0)
        self.assertTrue(folder.exists())
        import shutil
        shutil.rmtree(folder)

    def test_cleanup_skips_session_with_inflight_chunk_write(self):
        folder = SERVER.folder_for("e" * 32)
        folder.mkdir()
        SERVER.save_state(folder, {
            "created_at": 1, "updated_at": 1, "status": "uploading",
        })
        SERVER.ACTIVE_WRITES[folder.name] = 2
        try:
            self.assertEqual(SERVER.cleanup_expired(now=1 + SERVER.TTL + 10), 0)
            self.assertTrue(folder.exists())
            SERVER.ACTIVE_WRITES[folder.name] -= 1
            self.assertEqual(SERVER.cleanup_expired(now=1 + SERVER.TTL + 10), 0)
            self.assertTrue(folder.exists())
        finally:
            SERVER.ACTIVE_WRITES.pop(folder.name, None)
        self.assertEqual(SERVER.cleanup_expired(now=1 + SERVER.TTL + 10), 1)
        self.assertFalse(folder.exists())

    def test_cleanup_ttl_uses_last_successful_state_update(self):
        from unittest import mock
        folder = SERVER.folder_for("c" * 32)
        folder.mkdir()
        SERVER.save_state(folder, {"created_at": 100, "status": "uploading"})
        with mock.patch.object(SERVER.time, "time", return_value=200):
            SERVER.save_state(folder, SERVER.read_state(folder))
        self.assertEqual(SERVER.read_state(folder)["updated_at"], 200)
        removed = SERVER.cleanup_expired(now=200 + SERVER.TTL - 1)
        self.assertEqual(removed, 0)
        self.assertTrue(folder.exists())
        removed = SERVER.cleanup_expired(now=200 + SERVER.TTL + 1)
        self.assertEqual(removed, 1)
        self.assertFalse(folder.exists())

if __name__ == "__main__":
    unittest.main()
