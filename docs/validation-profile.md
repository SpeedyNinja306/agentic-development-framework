# I1 validation profile

## Supported contract subset

The Agentic Contract Profile 0.1 is a deliberately narrow internal evaluator,
not JSON Schema. A contract contains exactly `contract`, `artifact_format`, and
`root`. Rules may use only:

- `kind`: `object`, `array`, `string`, `integer`, or `boolean`
- field-only `required`, plus `fields` and `allow_unknown`
- `items`, `min_items`, `max_items`, and `unique`
- `allowed` or `equals`
- `min_length` and `max_length`
- `min_value` and `max_value`
- `semantic`: `artifact-id`, `rfc3339-offset`, `repo-relative-path`, or
  `skill-name`

Keyword value types and applicability are validated. Unknown constructs fail.
Objects use exact fields unless a contract explicitly enables unknown fields;
the five I1 contracts do not.

## Explicitly unsupported schema features

I1 does not implement JSON Schema. In particular, it does not support
`$schema`, `$id`, `$ref`, `$defs`, anchors, draft selection, references,
recursion, composition, conditionals, patterns, unevaluated properties,
advanced array evaluation, JSON Schema `format`, content annotations, defaults,
coercion, user-provided schemas, or custom keywords.

## Deterministic body validation

The validator checks exact required H2 sections while ignoring apparent
headings inside fenced code. Required sections must be nonempty. The task body
also uses the exact acceptance and verification lines documented in the format.
The validator does not semantically interpret general prose.

## Path safety and symlinks

All framework paths are repository-relative. The validator rejects empty paths,
NUL bytes, absolute paths, drive-qualified paths (including drive-relative
forms), UNC paths, backslash separators, NTFS alternate data streams, Windows
reserved device names, components ending in a dot or space, and any resolution
outside the canonical repository root. Canonical record paths use `/` on every
host. Containment is checked structurally after resolution, not by string
prefix.

Symlinks are not rejected globally. An ordinary input may resolve through an
in-repository symlink when its final target remains inside the repository and
satisfies the operation's type requirement. An escaping symlink is rejected.
Each immediate link target is checked, so a chain cannot leave the repository
and become acceptable merely by linking or traversing back into it. The same
portable component rules apply to link targets, preventing an apparently safe
link from hiding an ADS, reserved device name, or trailing-dot/space alias.
An integrity-sensitive operation rejects any symlink or Windows reparse-point
component because I1 does not define link provenance. The evidence system is
deferred, but the path API and tests lock this policy for later evidence inputs.

Ordinary path resolution may traverse an in-repository Windows junction when
the resolved target remains contained and satisfies the requested type; I1 does
not otherwise interpret reparse tags. Integrity-sensitive resolution fails
closed on all reparse points. Concurrent filesystem mutation can race a check
followed by a read, and hard links do not prove exclusive provenance. Those
limits are not hidden by a stronger integrity claim.

The symlink fixtures are constructed in temporary directories by the tests so
Git configuration cannot turn them into plain files. Tests cover a permitted
internal link, a rejected escaping link, and a link rejected by the
integrity-sensitive policy, plus escape/re-entry and parent-traversal chains. A
Windows host that cannot create symlinks must report those tests as skipped;
such a run is not evidence of symlink behavior.

## CLI contract

`python -m agentic_framework validate [root]` reads the five-record graph and
prints diagnostics sorted by path, location, code, and message. It never changes
framework records or runs a declared command, though Python may create ignored
bytecode caches during import. Exit codes are 0 for valid, 1 for invalid
artifacts, 2 for usage errors, and 3 for unexpected internal failure.

## Portability status

The implementation uses Python 3.11+ standard-library APIs intended for
Windows, macOS, and Linux. I1 conformance is executed on Windows. Native macOS
and Linux runs, path edge cases on those hosts, packaging, and CI remain
explicit pending portability work; I1 makes no untested cross-platform claim.
