# Source manifest validator

The browser page exports `nxnative-source-manifest.json`. Validate that report
before any upload or extraction:

```sh
python3 scripts/validate_source_manifest.py nxnative-source-manifest.json
```

The validator checks schema, file count, plain filenames, duplicate names,
supported extensions, positive byte sizes and SHA-256 syntax when supplied; a missing digest is explicitly marked for server-side verification. It labels NSP,
XCI, NSZ, XCZ and NUP as package candidates. ZIP/7z/RAR files are only marked
as archives requiring isolated extraction; they are not direct inputs to the
packing script.

**Security boundary:** the manifest is browser-generated and untrusted. Its size is client-reported, and the browser intentionally does not hash multi-gigabyte files in memory. The server must compute SHA-256 from the received bytes.
A future receiving service must stream-hash the actual uploaded object and
compare the digest before it accepts the object. This validator never authorizes
a survey or build, never reads package bytes, and never handles `prod.keys`.

A valid manifest is only the first intake gate. The receiver must verify bytes,
then inspect package metadata and determine whether the source is a base game,
update, DLC, NUP, or dump before invoking the existing survey/profile workflow.

## Filename portability checks

The validator rejects path separators, control characters, non-NFC Unicode filenames, and names ending in a space or dot. This keeps manifest names unambiguous across the iOS/macOS intake path and common filesystems. These checks validate metadata only; uploaded bytes are still independently hashed by the receiving service.
