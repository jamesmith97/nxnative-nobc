# ONE PIECE source intake and preflight

This runbook records the safe next steps for preparing a new game in this fork. It does not contain game files, title keys, or credentials.

## Current repository capabilities

The existing `scripts/build_ipa_from_nsp.py` already implements the new-game path:

1. Identify the title ID from the supplied game data.
2. Extract and inspect the game packages.
3. If no matching profile exists, write `<input>/<title ID>_survey/survey.md`.
4. Write a provisional profile under the build folder's `profile/<title ID>/` directory.
5. With the normal full-build path, continue through rewrite, shader preparation and packaging.

Use `--survey-only` to stop after the survey. Do not add a second Survey or Provisional Profile implementation around this script. The project documents the complete process in [Port another game](development.md#port-another-game).

## Accepted source types

| Input | `prod.keys` | Intake notes |
|---|---:|---|
| NSP / XCI / NSZ / XCZ package folder | Required | Include the base package and any updates / DLC intended for this test. |
| Extracted dump folder | Not required | Use the documented `base/`, `updates/<version>/`, and optional `dlc/` layout. |
| NUP container | Not required | The script reads the container's own metadata and game contents. |
| Existing build folder | Not required | Must contain the expected extracted build data; the script validates it in place. |

## ONE PIECE preflight sequence

1. **Acquire the source outside Git.** Keep the game archive in private storage or the runner's temporary workspace. Never commit NSP/XCI/NUP files, extracted game data, or keys.
2. **Verify the transfer.** Record the original filename, byte size and SHA-256. Reject incomplete downloads and HTML error pages masquerading as archives.
3. **Classify the input.** Confirm whether it is an NSP-family package set, NUP, dump folder, or existing build folder. Do not infer the format from the share-page URL.
4. **Protect keys.** For NSP-family input, obtain `prod.keys` through a protected secret or secure file handoff. Write it only to a temporary file with restrictive permissions, pass its path to the script, and delete it at job cleanup. Never print it, upload it as an artifact, or place it in the repository.
5. **Check package relationships.** Read the package metadata and verify base title ID, update title ID/version, DLC title IDs, and program/application relationships. Do not combine packages merely because their filenames look related.
6. **Run survey-only first.** Invoke `scripts/build_ipa_from_nsp.py <input> --survey-only` (and `-k <temporary-prod.keys>` for NSP-family input). Preserve the generated survey and logs as review artifacts, after checking they contain no secrets or game payload.
7. **Review the survey.** Confirm title ID, region/version, SDK, engine, graphics API, code modules, imports/hooks, memory assumptions, and any unresolved extraction or package warnings.
8. **Only after the survey passes**, prepare or review the provisional profile. A provisional profile is a best-effort starting point, not proof that the game boots.
9. **Do not start IPA packaging until the source and profile review are complete.** A real boot / graphics validation still requires a supported macOS + Xcode environment.

## SwissTransfer and runner constraints

A SwissTransfer share page is not necessarily a direct file URL. The repository currently has no SwissTransfer-specific downloader or game-intake workflow. Do not feed an arbitrary share-page URL to `curl` and assume the resulting file is the game archive; first implement and test the provider-specific download/redirect handling, including optional transfer passwords, expiry, size limits, integrity checks, and cleanup.

The upstream build instructions require Apple silicon macOS and Xcode 27.2. They also estimate that a first build needs roughly twice the game size plus 10 GB of free disk space. A 15.31 GB source therefore implies approximately 40.62 GB of free working space before allowing for runner overhead. A GitHub-hosted runner must be checked for both the required Xcode toolchain and sufficient free disk before the job starts; a job that fails these checks must stop before extraction or build.

## Current status

- Repository branch reviewed: `no-bc`.
- Existing tests and Python lint workflows are present.
- No dedicated source-intake / SwissTransfer workflow exists in the reviewed `.github/workflows/` directory.
- The existing survey and provisional-profile logic is already present in the packing script.
- No ONE PIECE source has been inspected in this run; title ID, region, base/update/DLC relationship and profile status remain unverified.
- No IPA build was started.

## Acceptance criteria before enabling an automated build

- [ ] A tested, provider-aware download method is available (or a verified direct-download URL is supplied).
- [ ] Downloaded bytes match the transfer's expected size and SHA-256 where available.
- [ ] Runner reports the supported Xcode version and enough free disk for the source plus build workspace.
- [ ] Keys are supplied only through a protected secret / secure handoff and are removed after the job.
- [ ] Survey-only completes and the generated report is reviewed.
- [ ] Base, update and DLC title IDs and versions are internally consistent.
- [ ] Provisional profile is reviewed; unresolved assumptions are documented.
- [ ] Only then may the separate IPA build job be enabled.
