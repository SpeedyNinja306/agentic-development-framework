+++
format = "agentic-handoff/v0.1"
task_id = "TASK-I1"
task_revision = 1
task_state = "ready-for-review"
recorded_at = "2026-10-22T17:02:28-05:00"
+++

# I1 handoff

## Summary

The I1 core-format vertical slice is implemented and ready for human review.

## Changed paths

Core package, five contracts, live and starter records, documentation, and the
I1 test suite are included in this commit.

## Verification

On Windows with Python 3.12.7, `python -m unittest discover -s tests -t .`
ran 62 tests successfully with 13 true-symlink tests and subtests skipped for
WinError 1314. Actual NTFS ADS and internal/external junction cases passed. Root and
starter CLI validation, bytecode compilation, deterministic-output/read-only
checks, and Git whitespace checks passed.

## Uncertainty

True-symlink integration behavior is unverified on this host. Python 3.11
lower-bound execution and native macOS/Linux execution also remain pending.

## Blockers

No code blocker. Full evidence for AC-003 requires a symlink-capable host or an
explicit human decision to accept that residual verification gap.

## Approvals

Human acceptance of the committed increment is required before I2 begins.

## Next action

Review the I1 commit and either accept it or request a bounded correction.
