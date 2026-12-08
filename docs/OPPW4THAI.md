# OPPW4THAI

Project name: **OPPW4THAI**
Purpose: produce a Thai-first iOS launcher/runtime package for the user's own Japanese-region ONE PIECE game dump, while reducing the installed IPA footprint.

## Product requirements

1. **Smaller IPA**
   - Measure the current IPA by component before changing packaging.
   - Separate runtime/app resources from game data only where the current Nxnative loader supports an external game-data location.
   - Prefer importing user-owned game data into app-managed storage; validate free space, file integrity, title ID, version and update compatibility.
   - Do not claim a size reduction target until a baseline and reproducible build exist.
2. **Thai-first launcher**
   - Thai is the default locale.
   - Audit every user-visible launcher string, settings label, status, validation message and error.
   - Preserve localization keys and provide a fallback locale for missing strings.
   - Verify Thai font rendering, tone marks, clipping, dynamic text and accessibility labels.
3. **Japanese ONE PIECE game**
   - Use only the user's own legally obtained dump and keys, kept out of the repository.
   - Identify exact base title ID, region, build/version, update and DLC relationships from supplied game metadata; do not infer them from a product name or unverified IPA.
   - Create a per-title Nxnative game profile only after the source survey supports its values.
   - Keep executable/runtime path distinct from game data. Do not replace an executable or rewrite a bundle identifier by guesswork.
4. **Build and validation**
   - Keep work on the existing Draft PR until intake/security and CI gates pass.
   - No IPA build, signing, installation or merge until source survey, profile, packaging design and CI checks are ready.
   - Test on supported hardware and report untested behavior explicitly.

## Source-survey findings (verified in repository source)

### External game data is already supported for RomFS

- `dm/ios/tools/build_ipa.sh` documents `DM_COPY_ROMFS=NO`: the game RomFS is omitted from the IPA.
- In that mode the build writes `romfs.id` into the app bundle. `dm/ios/Sources/main.m` accepts only a complete `Documents/romfs.img` whose identity matches that build; it also supports a `Documents/romfs` folder fallback. The locator checks the app bundle only as a fallback for normal bundled builds.
- `dm/tools/romfs_image.py` creates the single-file RomFS image. `scripts/push_romfs.sh` transfers it to the app's `Documents/romfs.img` and verifies the remote byte count before renaming the `.part` file.
- `dm/ios/tests/test_romfs_startup.py` exercises the actual locator, including slim-build identity rejection and a valid external image. `dm/ios/tests/test_ipa_unsigned.py` verifies that `DM_COPY_ROMFS=NO` omits RomFS while retaining the runtime and identity marker.

**Conclusion:** the runtime already has a tested external-storage path for the main RomFS. This makes a slim IPA technically viable without inventing a new resolver. It does not mean the app currently imports the data itself: the existing transfer script requires a connected device and developer tooling, so an iPhone-native import workflow remains separate work.

### DLC and other resources

- `main.m` resolves add-on content from `Documents/aoc` before the bundled `<App>/aoc`; an empty Documents folder explicitly overrides bundled DLC.
- The existing `push_romfs.sh` synchronizes DLC through AFC when available. Its comments explicitly warn that the `devicectl` path cannot safely replace DLC in the same way.
- Shader libraries and runtime resources remain packaged with the app. The current evidence does not justify moving them out.

### Packaging and launcher observations

- `pack_ipa.py` already packs the app, shaders, add-on content and RomFS from separate source mappings, supports skip rules and incremental reuse, and has regression tests for archive integrity and repeat builds.
- `Launcher.swift`, `LauncherRow.swift`, `LauncherSettings.swift` and `GameMenu.swift` currently contain many hard-coded English strings. Settings labels, notes and choice labels are generated from `dm/games/settings.tsv` and game control metadata, so translating only the SwiftUI chrome would leave substantial English text visible.
- `dm/ios/project.yml` currently has no localization resource catalog configured. A complete Thai-first pass must cover launcher chrome, dynamic setting metadata, game-language labels, errors/status text, and the in-game menu.

These findings are source-level evidence. No IPA has yet been built or inspected for this project, and no Japanese ONE PIECE dump has been surveyed.

### Title-ID guardrail

- The repository path `dm/games/01002B00111A2000/` is explicitly identified by its own `game.tsv` and README as **Hyrule Warriors: Age of Calamity**, not a ONE PIECE title. It is an existing sample profile only and must not be reused as the OPPW4 Japan title ID.
- The current `dm/games/README.md` profile index lists Hyrule Warriors profiles but no entry named ONE PIECE Pirate Warriors 4. This is only a repository-index finding; it does not identify the user's dump or prove which Japanese title ID it uses.
- No OPPW4 Japan title ID, region, base/update version or DLC relationship is asserted until the user's supplied control metadata and source files are inspected.

## Game package input and runtime separation

The user's game source is maintained separately from the iOS application. The supported source layout is:

- Base game: a base `.nsp` (or supported XCI/NSZ/XCZ package).
- Update: zero or more update packages, selected by the package metadata/version.
- DLC: separate add-on-content packages; these are not merged into the IPA.

The existing `scripts/build_ipa_from_nsp.py` pipeline scans package content metadata, groups base/update/DLC by title ID, extracts the selected game version, and produces the runtime data separately from the app. The script requires the user's own `prod.keys` for NSP/XCI package extraction. An already-extracted dump can instead use the documented `base/`, `updates/<version>/`, and `dlc/` layout without package keys.

The iOS runtime's current external-data contract is **not raw NSP import**:
- Main game data is loaded from `Documents/romfs.img` (or the existing folder fallback where permitted) and checked against the build's `romfs.id` when present.
- Add-on content is resolved from `Documents/aoc` before bundled `<App>/aoc`.
- Therefore, Base.nsp / Update.nsp / DLC remain source inputs to the preparation pipeline; they are not copied into the IPA and are not currently consumed directly by the iOS launcher.
- The SwiftUI import control currently accepts a prepared `.img` file only. It does not yet import raw NSPs or a DLC directory from Files.

Do not describe the launcher as supporting direct Base.nsp, Update.nsp, or DLC import until that feature is implemented and tested. The target UX is to keep the IPA small and the game packages/data separate, with a reliable import path for the prepared RomFS image and DLC data.

## Work plan

1. Inspect current branch, CI, packer, iOS app target, launcher/UI resources and game-profile conventions.
2. Establish the supplied reference IPA's actual structure and record component sizes. Do not rely on metadata reported without successful file inspection.
3. Inspect the user's Japanese game dump through the secure intake workflow; produce a survey and verify base/update/DLC identity.
4. Design and test the external game-data loading path and a size report.
5. Implement Thai-first launcher localization and font/layout validation.
6. Add the verified ONE PIECE Japan game profile and game-specific fixes only when supported by binary evidence.
7. Run CI and device validation; produce an unsigned IPA only after all required gates pass.

## Current known constraints

- Repository: `jamesmith97/nxnative-nobc`, branch `agent/one-piece-source-intake`, PR #1.
- PR #1 is intentionally Draft and must remain unmerged during this work.
- The current PR describes a source-intake prototype; it explicitly says no ONE PIECE source has yet been inspected and no IPA build has started.
- Game dumps, keys and extracted game content must never be committed.
- A secure browser session/token broker is still required before exposing the intake API publicly.
- Do not claim the reference IPA was reconstructed, validated or inspected unless all supplied parts are actually available and the resulting archive passes verification.


### Latest implementation log (2026-12-08, separate DLC import)

- Added a Thai Launcher action to select a prepared DLC `aoc/` folder from Files.
- The importer copies the folder to `Documents/aoc.importing`, checks that at least one numeric-index `.img` exists, checks each image is a regular non-empty file, verifies copied image count and sizes, then promotes it to `Documents/aoc` with backup/rollback.
- Uses security-scoped access and `NSFileCoordinator` for the selected folder.
- This is a **prepared DLC image folder importer**, not a raw DLC NSP installer. Base.nsp / Update.nsp / DLC NSPs still require the host preparation pipeline and the user's own keys.
- Source-level verification after commit confirmed the picker, destination paths, numeric filename guard, size/count checks, backup rollback and security-scope/coordinator calls. No Xcode/Swift compile, CI run or device test has yet verified this change; keep PR Draft.

## Progress reporting

Report completed work by verified milestones, not estimated percentages. Record CI results, commit IDs, source survey findings and unresolved blockers in the PR.

## Latest implementation log (2026-12-08)

### Completed source-level work

- Added Thai translations for the remaining iOS boot, RomFS, DLC, program-selection, cloud-save and progress diagnostics on the intake branch.
- Added iOS localization regression assertions for boot diagnostics, preserved C format tokens, cloud-save fallback messages, launcher progress text, VoiceOver labels and direct SwiftUI literals.
- Added intake API regression coverage for bearer-token rejection, out-of-order chunk rejection, exact-origin CORS preflight, and immutability after integrity finalization.
- Confirmed from repository source that the existing slim-IPA path supports external Documents/romfs.img with a per-build identity marker, and that the existing device transfer helper is not an iPhone-native import workflow.
- Reconfirmed that the sample profile 01002B00111A2000 is Hyrule Warriors: Age of Calamity and must not be reused for ONE PIECE.

### Verification and blockers

- The two dedicated workflows are present on the branch: .github/workflows/intake-tests.yml and .github/workflows/ios-thai-regression.yml.
- GitHub returned no workflow run and no combined status for the latest inspected commits. Regression tests have been added but are not reported as passing.
- No supplied ONE PIECE Japan package bytes or verified reference IPA bytes are available in this branch context. Therefore no title ID, base/update/DLC relationship, archive structure or size baseline is asserted.
- Intake remains a private prototype: a short-lived token broker, per-user quotas and operational controls are still required before public exposure.
- No IPA build, signing, device installation or merge was started. PR #1 remains Draft.


## Batch implementation log (2026-12-08, follow-up)

- Hardened CORS preflight handling: only GET/POST/PUT/OPTIONS are advertised, and unapproved requested methods or headers are rejected with HTTP 403.
- Added regression tests for invalid CORS methods and headers; the intake API test module now contains 14 test methods.
- Hardened source-manifest filenames against control characters, non-NFC Unicode forms, and trailing spaces/dots; added corresponding tests. The source-manifest test module now contains 11 test methods.
- Audited direct SwiftUI string literals in Launcher, LauncherRow, PrewarmUpload, and GameMenu: the source scan found no English-only literal matches in those four files.
- Latest changes are committed to the intake branch. GitHub reports no workflow runs and no combined status for the tested commit SHAs, so all new tests remain unverified until CI executes.
- No ONE PIECE source or reference IPA bytes have been provided to this branch; title ID, region, package relationships and IPA size remain unverified. No build, signing, installation or merge has been performed.

### RomFS image safety follow-up (2026-12-08)

- Source review found that the RomFS packer followed symbolic links while enumerating the source tree and opening file contents. A linked file or directory could therefore cause data outside the selected RomFS root to be packed.
- Updated source enumeration and cache identity to use non-following metadata checks; symbolic links and non-regular entries are rejected. File copying uses a no-follow open where the platform supports it and verifies the opened descriptor is a regular file.
- Added regression coverage for file, directory and root symlinks, plus simulated write failure. The failure test verifies the previously published image remains intact and temporary image/sidecar files are cleaned.
- Added a dedicated GitHub Actions workflow for the RomFS identity and source-safety tests. CI execution is pending; these changes are not yet marked as passing.
- Cache reuse still requires an exact source digest plus the published image's file identity. A failed publication may leave the prior image in place, but its old sidecar will not authorize reuse if the image identity no longer matches.
- No game dump or reference IPA was available for source survey. No title ID or package relationship is asserted; no IPA build, signing, installation or merge was started.

- Resolved the DLC extraction cache identity gap: `extract_aoc()` now includes a SHA-256 fingerprint of every selected DLC package's bytes, in addition to the extractor source identity, package metadata and DLC selection. This prevents two different package byte streams with the same name, size and modification time from reusing one another's extracted image.
- The content fingerprint is a sequential read of selected DLC inputs on each build, including cache-hit builds. This is an intentional correctness/performance trade-off; a future optimization must preserve byte-level identity rather than reverting to metadata-only checks.
- Added a regression test that changes a DLC package's bytes while deliberately preserving its name, size and modification time, and asserts that extraction runs again. Added a dedicated GitHub Actions workflow for this test. CI has not yet reported a run, so the regression is implemented but not yet verified by GitHub.

### DLC cache identity implementation batch (2026-12-08)

- Changed `scripts/build_ipa_from_nsp.py` so `extract_aoc()` includes a SHA-256 content fingerprint for every selected DLC package in its reuse key. This closes the equal-name/equal-size/equal-mtime collision found in source review.
- Added `DlcExtractionCache.test_same_size_and_mtime_but_different_dlc_bytes_are_not_reused` to `dm/tools/tests/test_nsp_dump.py`. It deliberately rewrites the package bytes while restoring the exact original size and modification time, then checks that extraction runs again and publishes a different image.
- Added `.github/workflows/dlc-cache-regression.yml`, using the repository's pinned Python test dependencies plus `zbic`.
- Relevant commits: `5f527bc` (DLC content fingerprint), `73a0388` (cache regression test), `40f56cf` (workflow), `1e35b1c` (pinned dependencies), `35d4334` (assert changed output image).
- GitHub's workflow-run and combined-status queries currently return no runs/statuses for the inspected push and pull-request events. The implementation and tests are committed, but the test result is **pending CI**, not passed.
- PR #1 remains open and Draft. No source package or reference IPA was available for the ONE PIECE Japan survey; no title ID, package relationship, build, signing, installation or merge is asserted.

### Intake session expiry and regression follow-up (2026-12-08)

- Fixed upload-session expiry semantics in `services/intake/server.py`: cleanup now uses `updated_at` (last successfully saved/acknowledged state) with a backward-compatible fallback to `created_at`. Long-running uploads that continue to acknowledge chunks are no longer expired solely because the session was created more than the TTL ago.
- `save_state()` initializes `updated_at` on session creation and refreshes it on subsequent persisted state transitions. Failed/unacknowledged chunks do not refresh the session because they do not advance state.
- Added `test_cleanup_ttl_uses_last_successful_state_update` to `dm/tools/tests/test_intake_server.py`; documented the TTL as inactivity-based in `docs/intake-api.md`.
- Corrected the DLC cache regression fixture to create the extraction temporary directory before the mocked extractor writes its output image.
- Commits: `c4a8344` (fixture directory), `d763773` (idle-based TTL), `e334c75` (TTL regression), `466a68b` (API docs).
- GitHub Actions dispatch is not exposed through the connected GitHub actions available in this session. The latest head's push/pull_request run queries previously returned zero runs; no test is reported as passing until GitHub Actions reports a completed successful run.
- PR #1 remains Open / Draft. No ONE PIECE source or reference IPA bytes are available for survey; no title ID or package relationships are asserted. No IPA build, signing, installation or merge was started.

### Automatic intake quota reclamation (2026-12-08)

- Added an automatic `cleanup_expired()` pass to upload creation, before active-session and disk-reserve quota checks. Expired upload folders no longer remain counted against the active-session cap until an operator separately runs the cleanup command.
- Added `test_create_upload_reclaims_expired_session_before_active_limit_check`: with the active-session cap set to one, an expired stale session is reclaimed and a new upload can be created.
- Updated `docs/intake-api.md` to document automatic reclamation on new upload creation.
- Commits: `4b91c3e` (server cleanup), `284de67` (regression test), `bc2c5e5` (API documentation).
- Re-fetched all three changed files at PR head `bc2c5e5a048c703703edafa4490f2556de81fb29` and confirmed the code, test and documentation are present. GitHub currently reports no push runs, pull-request runs or combined status for that head; this is not a passing CI result.
- PR #1 remains open and Draft. No ONE PIECE source package or reference IPA has been supplied in the current conversation files (only the project screenshot is attached), so game metadata survey remains blocked. No IPA build, signing, installation or merge was started.

### In-flight upload cleanup race fix (2026-12-08)

- Found a race in which a new upload could trigger expiry cleanup while an older request was still streaming a chunk to a temporary file. The session's last acknowledged state could be older than the TTL even though a live request was using its directory.
- Added a process-local active-write registry around the streaming portion of `do_PUT()`. Expiry cleanup skips sessions with active chunk writes; the request still uses the existing lock only for state transitions, so unrelated uploads are not serialized for the duration of network I/O.
- The registry uses a per-session reference count rather than a set, because two concurrent chunk requests for one upload ID must not let the first finishing request unregister the second.
- Added `test_cleanup_skips_session_with_inflight_chunk_write`, which verifies cleanup retains the session while two writes are active, retains it after one completes, and removes it only after the last active write is gone.
- Commits: `04f00e5` (active-write guard), `5088433` (initial cleanup regression), `855785a` (reference-count concurrency correction), `0b115ec` (overlapping-write test), `4e7fe1a` (API documentation).
- Re-fetched server, regression test and API documentation at the current PR head and confirmed the code paths and test are present. GitHub reports no push or pull-request workflow runs and no combined status for this head; CI is still pending and must not be described as passing.
- PR #1 remains Open / Draft and unmerged. No ONE PIECE Japan source package or reference IPA bytes are available for source survey; no title ID, base/update/DLC relationship or profile is asserted. No IPA build, signing, installation or merge was started.

### Concurrent chunk-write cleanup protection (2026-12-08)

- Prevented expiry cleanup from deleting a session while a chunk request is streaming its body into a temporary file.
- Active chunk writes are tracked per upload ID with a reference count, not a boolean/set. This matters when two requests for the same upload overlap: completion of the first request must not unregister the second request.
- Cleanup skips an upload ID while its active-write count is nonzero. The registry is process-local, consistent with the documented single-instance intake service; it is not a multi-process coordination mechanism.
- Added regression coverage for two overlapping writes: cleanup must retain the expired session while the count is two and still retain it after the count falls to one; it may remove it only after the final write ends.
- Commits: `04f00e5` (active-write guard), `5088433` (cleanup test), `855785a` (reference-count implementation), `0b115ec` (overlap regression), `4e7fe1a` (API documentation).
- Latest source/test/docs were re-fetched and inspected. GitHub still reports zero push runs, zero pull-request runs, and no combined status for the current head; this code is committed but not yet runtime-tested by CI.
- PR #1 remains Open / Draft and unmerged. Source survey and IPA packaging remain gated on verified game/reference-IPA bytes and successful CI.

### Source manifest schema type hardening (2026-12-08)

- Security review found Python's `bool` is a subclass of `int`, so the previous `schema != 1` comparison accepted JSON `true` as schema version 1.
- Updated `validate_source_manifest.py` to explicitly reject boolean schema values before comparing the version.
- Added `test_rejects_boolean_schema` to `dm/tools/tests/test_source_manifest.py`; the existing positive schema-1 coverage remains unchanged.
- Commits: `9763887` (strict schema type check), `bdbd045` (regression test).
- Files are committed to the PR branch. CI/runtime test result remains unverified until a GitHub Actions run reports completion; no run is claimed as passing.



### Early rejection of invalid upload file indexes (2026-12-08)

- Hardened `do_PUT()` to validate the requested file index against the manifest while holding the session lock, before registering an active write or reading the request body.
- This prevents out-of-range file indexes from consuming a chunk body or creating temporary files; the request returns HTTP 400.
- Added `test_rejects_file_index_outside_manifest_before_reading_chunk`, which checks the status, absence of temporary/part files, and cleanup of the active-write counter.
- Updated `docs/intake-api.md` with the early-rejection behavior.
- Commits: `2275f99` (server guard), `f3aec99` (regression test), `b512a60` (API docs).
- GitHub Actions has not yet reported a run for the resulting head; the regression is committed but not marked as passing.


### RomFS symlink regression coverage (2026-12-08)

- Audited the existing RomFS packer hardening: source traversal uses `lstat`/no-follow checks, rejects symlink entries and non-regular files, and opens payloads with `O_NOFOLLOW` where available.
- Added regression tests for a symlinked file inside RomFS, a symlinked directory inside RomFS, and a symlinked RomFS root. Each test asserts packing is rejected and no output image is published.
- These tests cover the intended boundary between the extracted game-data tree and paths outside it. They are committed but not yet reported as passing because GitHub Actions has not produced a run for the current head.
- Commit: recorded in the current PR branch after the test update.


### RomFS special-file regression coverage (2026-12-08)

- Extended the dedicated RomFS identity/source-safety regression suite with a FIFO (named pipe) case.
- The test verifies that source enumeration and packing reject a FIFO as a non-regular filesystem entry, and that no output image is published.
- The regression is committed but has not been executed in this session; GitHub Actions must report a completed run before it can be marked as passing.


### RomFS non-blocking special-file open (2026-12-08)

- Source review identified a race window between filesystem type inspection and opening a payload: a regular file could be replaced by a FIFO before os.open(), causing a blocking read-only open before the descriptor-type check.
- copy_file() now requests O_NONBLOCK where supported, in addition to O_NOFOLLOW, then retains the descriptor-level regular-file check. Nonblocking mode is ignored for ordinary regular-file reads on supported POSIX systems.
- Added a direct FIFO-open regression test to ensure the packer rejects the special file instead of waiting for a writer.
- The code and regression are committed; no CI result is available yet.


## DLC importer hardening follow-up

The iOS prepared-DLC folder importer now recovers `Documents/aoc.previous` if an interrupted replacement left no active `Documents/aoc`. If the active target already exists, a leftover backup is treated as stale and cleaned before the next import.

The selected prepared folder is restricted to direct regular `.img` files only. Each filename must be a unique numeric DLC index from 0 through 2000; symlinks, empty files, nested folders, and unrelated entries are rejected. The importer continues to stage, compare file counts and sizes, then atomically promote with rollback.

A source-level regression assertion was added to `dm/ios/tests/test_launcher_thai.py`. The macOS/Foundation startup locator test confirms the runtime searches Documents before bundled DLC and that an empty Documents folder intentionally selects no DLC. These are source/test additions only: no current-head Actions run, Swift compile, macOS test execution, or device test has been recorded.


### DLC index compatibility correction (2026-12-08)

- Cross-checked the iOS folder importer against `scripts/build_ipa_from_nsp.py::extract_aoc`: the host pipeline writes `aoc/<index>.img`, where `index = DLC title ID - base title ID - 0x1000`. This is zero-based and can legitimately produce index 0.
- Updated the iOS importer and its regression assertion to accept unique indices 0–2000. The importer still requires direct, non-empty regular `.img` files.
- Fixed recovery failure handling so a failed backup restoration prevents a new import from proceeding, and corrected Swift string interpolation in the recovery error.
- This establishes the filename/layout contract from source. It does not validate image contents or prove that the current game dump's DLC images are compatible; build and runtime tests remain pending.
