# Streaming intake API

This is a receiving service, not a game parser or build runner. It streams chunks
to a mounted persistent volume and hashes the completed files from disk. It
does not read a multi-gigabyte file into RAM.

## Configuration

- `NXNATIVE_UPLOAD_TOKEN`: random bearer secret, at least 32 characters.
- `NXNATIVE_ALLOWED_ORIGINS`: comma-separated exact HTTPS origins of the web UI.
- `NXNATIVE_UPLOAD_DIR`: persistent volume path (default `/data/uploads`).
- `NXNATIVE_MAX_FILE_BYTES`: default 80 GiB.
- `NXNATIVE_MAX_TOTAL_BYTES`: default 100 GiB.
- `NXNATIVE_CHUNK_BYTES`: default 16 MiB; allowed 1–64 MiB.
- `NXNATIVE_UPLOAD_TTL_SECONDS`: default 24 hours of inactivity since the last successfully acknowledged state update (not a hard limit from session creation). Expired sessions are also reclaimed when a new upload is created, before active-session and free-space quotas are checked. Cleanup skips sessions with in-flight chunk writes so concurrent requests are not deleted while their bodies are streaming; active writes are reference-counted per session.
- `PORT`: default 8080.

Never put the bearer token in the static browser page or source control. A
public deployment needs an authenticated session/token broker; the browser
must not contain a shared service-wide secret. The API is therefore not ready
to expose to the public web page until that broker is implemented.

## API

All endpoints except preflight require `Authorization: Bearer …`. Origins are
checked against the exact allowlist.

1. `GET /health` — liveness only.
2. `POST /v1/uploads` — JSON manifest; returns an upload ID and chunk size.

The manifest is schema 2 and contains only `base`, `update` and `dlc`
package roles. Exactly one Base package is required; multiple Update and DLC
packages are allowed. Each entry must be NSP, XCI, NSZ or XCZ. The validator
checks the declared roles and file metadata, but these are client declarations:
after finalization, a separate trusted package inspector must verify actual
Base/Update/DLC title-ID and version relationships before survey. NUP and
archive uploads are outside this project's three-component intake contract.
3. `PUT /v1/uploads/{id}/files/{index}` — raw bytes with
   `Content-Range: bytes start-end/total`. Chunks must be sequential, at most
   the configured chunk size, and retried from the last acknowledged offset.
4. `POST /v1/uploads/{id}/finalize` — streams every completed file from disk,
   verifies byte count and SHA-256, and marks the intake as integrity-verified.

The final response always has `ready_for_survey: false` and
`build_enabled: false`. A separate metadata inspection/classification gate is
required before the existing survey/profile process can be called.

## Storage and deployment

Mount a persistent volume at `/data`. Run behind HTTPS. Keep upload folders
private (0700), restrict CORS, set a high-entropy token, monitor disk capacity,
and run `cleanup_expired()` periodically from a separate scheduled process.
Do not store `prod.keys` alongside game packages. Do not commit game files,
keys, tokens, or upload data.

This service is a minimal single-instance prototype: it has no multi-instance
coordination, resumable chunk checksums, account-level quotas, malware scanning,
or token broker. Do not scale horizontally or expose it to untrusted users
until those controls are added and reviewed.


## Expired-upload cleanup

Run `NXNATIVE_CLEANUP_ONLY=1 python server.py` as a scheduled one-shot process using the same persistent upload volume and TTL configuration. It removes expired upload sessions and prints only the number removed. Do not run this cleanup command concurrently with active upload workers on a shared multi-instance volume; the current implementation is single-instance/local-filesystem only.


## Storage and session guardrails

The service limits active uploads with `NXNATIVE_MAX_ACTIVE_UPLOADS` (default 3) and preserves a free-space reserve with `NXNATIVE_MIN_FREE_BYTES` (default 2 GiB). Before creating a session, it rejects requests with HTTP 429 when the active-session cap is reached or HTTP 507 when the declared upload size plus reserve exceeds currently free disk space. These checks are single-process safeguards, not a substitute for platform-level volume quotas or multi-instance coordination. Configure limits for the actual persistent volume before deployment.


### Strict preflight validation

The intake API accepts only preflight methods in its explicit allowlist (GET, POST, PUT, OPTIONS) and request headers in its allowlist (Authorization, Content-Type, Content-Range). Unknown requested methods or headers receive HTTP 403 before the browser is told that the preflight is permitted.

### Expiry cleanup behavior

The cleanup helper distinguishes an omitted timestamp from an explicit timestamp of zero. This makes expiry behavior deterministic in tests and avoids replacing valid epoch-based test inputs with the current wall clock.


### Upload file-index validation

The intake endpoint validates a requested file index against the manifest before it begins reading a chunk body. An out-of-range index is rejected with HTTP 400 without creating a temporary chunk or part file.


## Browser upload client

The browser page includes a sequential chunk uploader in `web/intake-upload.js`.
It sends the selected local File objects directly to the configured Intake HTTPS
origin using `Blob.slice()`; it does not read multi-gigabyte files into memory.
The browser sends schema-2 metadata with a null SHA-256 and the server hashes
the completed files from disk during finalization.

For the current private, single-operator prototype, the operator enters the
Intake URL and bearer token into the page at runtime. The token is held only in
the page's JavaScript memory: it is not saved to local storage, cookies, a
manifest, or the repository. Never paste the token into chat or share the page
with untrusted users. This is a manual private credential handoff, not an
account/session broker; do not present it as a public multi-user upload service.

The client requires CORS to allow the exact origin serving `web/index.html`.
It uploads files sequentially and reports the server-acknowledged offset. A
failed upload reports its session ID; the current UI does not yet offer a
session-resume picker, so retain the selected files and session ID for support.
The server's TTL cleanup eventually removes abandoned sessions.

Deployment remains a separate prerequisite: provision a private HTTPS service,
persistent volume, high-entropy server-side token, and exact origin allowlist.
No live endpoint or credentials are committed by this change. Do not attempt
an upload until the service health endpoint is reachable from the browser.
