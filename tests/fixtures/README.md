# Test fixtures

`frontmatter/valid.md` is a valid parser fixture. `contracts/` contains a
deliberately unsupported JSON-Schema-shaped contract. `path_safety/` supplies
the regular files used by runtime symlink fixtures.

The three symlink fixtures are created inside a temporary directory during the
test run: an in-repository link, an escaping link, and an integrity-sensitive
evidence-input link. Creating them at runtime preserves actual link semantics
when the repository is checked out on Windows. A host that denies symlink
creation reports those cases as skipped, not passed. Additional runtime chains
cover escape/re-entry and parent traversal without storing platform-dependent
links in Git.
