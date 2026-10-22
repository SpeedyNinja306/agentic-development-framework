# Agentic Contract Profile 0.1

The JSON files in this directory are private, closed contracts used by the I1
validator. They are not JSON Schema, do not claim compatibility with any JSON
Schema draft, and are not a public extension mechanism.

The profile recognizes exactly three top-level keys: `contract`,
`artifact_format`, and `root`. A rule recognizes only the keywords documented
in `docs/validation-profile.md`. Unknown keys, kinds, and semantics fail closed.
