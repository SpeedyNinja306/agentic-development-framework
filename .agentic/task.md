+++
format = "agentic-task/v0.1"
id = "TASK-I1"
revision = 1
project_revision = 1
state = "ready-for-review"
mode = "standard"
risk_profile = "agentic-risk/v0.1"
risk_yes = []
risk_unknown = []
context = ["docs/artifact-formats.md", "docs/validation-profile.md"]
approval_refs = []
+++

# I1: core-format vertical slice

## Goal

Implement and commit the Git-backed core-format vertical slice approved by the
user, including the corrected operation-sensitive symlink policy.

## Scope

Five live records and a starter, strict TOML-frontmatter parsing, a closed
contract evaluator, deterministic diagnostics, a validation CLI, documentation,
and unit/CLI tests.

## Non-goals

No skills, adapter behavior, risk/gate automation, approval fingerprints,
lifecycle transition engine, command runner, hashing, generated evidence or
context, initializer, MCP, plugin, UI, service, or third-party dependency.

## Acceptance criteria

- AC-001: The five live records and starter validate through the I1 CLI.
- AC-002: Strict parsing and closed contract evaluation reject invalid input deterministically.
- AC-003: Path safety permits safe in-repository symlinks and rejects escapes and integrity-sensitive symlinks.
- AC-004: The declared Windows unit and validation commands pass without executing declared project commands.

## Constraints and context

Use Python 3.11+ standard library only. Markdown is the human authoring format;
JSON is private contract data. Keep I1 within the approved increment.

## Plan

Build the format path end-to-end, exercise it with valid and adversarial tests,
review the full diff, record verification, and create one commit.

## Verification

- AC-001 -> command:validate
- AC-002 -> command:test
- AC-003 -> command:test
- AC-004 -> command:test

## Approvals and unknowns

The user approved the implementation plan and I1 in this session. Formal
approval records and fingerprints are deferred; `approval_refs` is therefore
empty in this increment. This Windows account cannot create true symlinks, so
13 true-symlink tests and subtests are present but not executed here.

## Progress

Implementation is complete and ready for human review after the I1 commit. The
handoff records the executed evidence and the unverified symlink boundary.
