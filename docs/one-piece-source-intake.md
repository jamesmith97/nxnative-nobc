# ONE PIECE Base / Update / DLC intake and preflight

This runbook defines the only game-source inputs for OPPW4THAI. It contains no game files, title keys, or credentials.

## Agreed game-source contract

The project uses exactly three game components:

| Component | Required role | Validation |
|---|---|---|
| **Base** | Japanese-region ONE PIECE base-game package | Read and record its title ID, region, program identity and package integrity |
| **Update** | Update package matching the Base title | Verify title-ID relationship, version and program/application relationship |
| **DLC** | Add-on-content packages belonging to the same Base title | Verify each DLC title ID and its index relationship to the Base title |

These are the only game-source inputs. Do not add a standalone `romfs.img`, prepared RomFS image, dump folder, NUP container, or existing build folder as a user-facing requirement. Any extracted files or runtime images produced by the host pipeline are internal build artifacts, not extra source components.

For NSP-family packages, the existing host extraction pipeline requires the user's own `prod.keys`. The key file is a protected build prerequisite, not a fourth game component. It must never be committed or exposed in logs/artifacts.

## Existing repository pipeline

The existing `scripts/build_ipa_from_nsp.py` already scans package metadata, groups Base / Update / DLC by title ID, extracts the selected game version, and prepares runtime data. Use this pipeline; do not create a parallel package survey/extraction implementation.

Use its `--survey-only` mode first. Do not proceed to a full IPA build until the survey establishes the package identities and the ONE PIECE profile assumptions are reviewed.

## Preflight sequence

1. **Receive the three source components privately.** Keep Base, Update and DLC outside Git and outside public artifacts.
2. **Verify transfer integrity.** Record each original filename, byte size and SHA-256. Reject incomplete downloads, HTML error pages, or files whose bytes do not match the expected transfer metadata.
3. **Classify the packages by metadata.** Do not infer component identity from filenames alone.
4. **Protect keys.** Supply `prod.keys` through a protected secret or secure file handoff. Write it only to a temporary file with restrictive permissions, pass its path to the host pipeline, and delete it during cleanup. Never print it, upload it as an artifact, or place it in the repository.
5. **Check package relationships.** Verify the Base title ID and region, the Update title ID/version and program relationship, and each DLC title ID/index relationship. Do not combine packages merely because their filenames look related.
6. **Run survey-only.** Invoke `scripts/build_ipa_from_nsp.py <private-package-folder> --survey-only -k <temporary-prod.keys>`. Preserve only the generated survey and safe logs after checking that they contain no secrets or game payload.
7. **Review the survey.** Confirm title ID, region/version, SDK, engine, graphics API, code modules, imports/hooks, memory assumptions, package relationships and unresolved extraction warnings.
8. **Review the provisional profile.** The script may create a provisional profile for a title with no existing profile. Treat it as a best-effort starting point, not proof that the game boots.
9. **Only then run the full host build.** Keep generated runtime data separate from the app package according to the actual Nxnative build contract. Do not ask the user to supply a standalone `romfs.img`.
10. **Validate the IPA.** Check archive integrity, app bundle identity, resource inclusion/exclusion, size breakdown and signing state. Device installation and gameplay validation remain separate gates.

## Launcher scope

- Thai is the default Launcher language.
- The Launcher must not present the legacy prepared-`.img` picker or prepared-`aoc/` folder picker as the agreed Base/Update/DLC workflow.
- Direct on-device NSP import/extraction is not implemented or verified. Do not claim that the iPhone Launcher installs Base.nsp, Update.nsp or DLC NSPs.
- The three packages are processed by the host build pipeline unless a later, tested on-device extraction implementation is explicitly approved.

## Host runner constraints

The upstream build instructions require Apple silicon macOS and Xcode 27.2. They estimate that a first build needs roughly twice the game size plus 10 GB of free disk space. Check the actual source size, available disk and installed Xcode toolchain before extraction/build. A runner that fails these checks must stop before consuming the source packages.

## Current status

- Repository: `jamesmith97/nxnative-nobc`.
- Working branch: `agent/one-piece-source-intake`; PR #1 remains Draft.
- The package survey/extraction pipeline exists in `scripts/build_ipa_from_nsp.py`.
- The legacy prepared-image and prepared-DLC-folder import controls have been removed from the Launcher. It now starts the already-prepared runtime; Base/Update/DLC package preparation remains on the host.
- No verified ONE PIECE Base, Update and DLC package set has been surveyed in the current repository session. The title ID, region, update version and DLC relationships remain unverified.
- No new IPA build, signing, installation or merge is claimed by this runbook update.

## Acceptance criteria before automated full build

- [ ] Base, Update and DLC source packages are all present in private workspace.
- [ ] Transfer sizes and SHA-256 values are verified.
- [ ] Protected `prod.keys` is available to the extraction job and is removed at cleanup.
- [ ] Survey-only completes without unresolved package identity errors.
- [ ] Base / Update / DLC title IDs and versions are internally consistent.
- [ ] The correct Japanese ONE PIECE title profile is reviewed; no unrelated sample profile is reused.
- [ ] Host runner has supported Apple silicon macOS, Xcode 27.2 and sufficient free disk.
- [ ] Full build, archive checks and supported device validation pass before IPA is called ready.
