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

## Architecture hypothesis (must be validated)

- iOS app bundle: launcher UI, Nxnative runtime, required frameworks and minimal immutable resources.
- App-managed external storage: imported game data and per-game mutable data.
- Runtime: loads the selected title through a verified profile and supported content layout.
- Launcher: Thai UI for game selection/import, integrity checks, graphics/audio/controller settings, logs and storage management.

This is a design hypothesis, not a statement that current code already supports external game data. First trace the packer, app bundle layout, runtime resource lookup and iOS file access model. If the runtime requires files inside the bundle, implement and test an explicit external-data resolver before moving large assets out.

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

## Progress reporting

Report completed work by verified milestones, not estimated percentages. Record CI results, commit IDs, source survey findings and unresolved blockers in the PR.
