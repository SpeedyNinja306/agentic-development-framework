# I1 artifact formats

## Envelope

Each canonical record is UTF-8 Markdown with TOML 1.0 frontmatter between
standalone `+++` lines. The opening delimiter is the first line. UTF-8 BOMs,
malformed or duplicate TOML keys, native TOML dates/times, floating-point
values, and frontmatter over 64 KiB are rejected. LF and CRLF are accepted.

`AGENTS.md` is deliberately only a bootstrap router and has no frontmatter.

## Singleton project graph

I1 has one current project index at `.agentic/project.md`. It points to one
instructions record, one commands record, one active task, and one current
handoff. The referenced files may live at other safe repository-relative paths.
Multiple active tasks, history, queues, and concurrent handoffs are deferred.

The checked-in `starter/` is a template overlay and fixture. Its validation
command becomes runnable when the validator package is present at the project
root or installed on Python's module path; standalone packaging is not part of
I1.

### Project charter/index

Format `agentic-project/v0.1` requires an ID, positive revision, default mode,
configuration state, and the four artifact paths. Its body records purpose,
boundaries, canonical sources, and constraints.

### Project instructions

Format `agentic-instructions/v0.1` requires a positive revision. Its body keeps
universal rules, project conventions, and approval boundaries concise.

### Development commands

Format `agentic-commands/v0.1` requires one or more command declarations. Each
has a lowercase ID, nonempty argument vector, safe working directory, timeout,
allowed exit codes, and closed side-effect label. Validation never runs them.

### Active task contract

Format `agentic-task/v0.1` requires an ID, revision, current project revision,
state, mode, risk-profile identifier, explicit yes/unknown risk lists, selected
context paths, and approval references. Body acceptance criteria use
`- AC-NNN: description`; verification mappings use
`- AC-NNN -> command:command-id` for declared deterministic commands or
`- AC-NNN -> manual:short procedure` when model-independent judgment is
unavoidable. I1 validates command references and the presence of a manual
procedure but does not execute or certify either kind of evidence.

`agentic-risk/v0.1` is only a structural profile marker in I1. Risk labels are
unique lowercase names; a label cannot appear in both yes and unknown lists.
I1 does not interpret labels or derive mode/gates. Approval references are
well-formed identifiers only and are not authenticated or resolved in I1.

### Handoff/status

Format `agentic-handoff/v0.1` snapshots the current task ID, revision, state,
and a timestamp with explicit RFC 3339 offset. Those task fields must equal the
current task. Its body reports changes, verification, uncertainty, blockers,
approvals, and next action.

## Revision limit

I1 verifies positive revisions and current task/project and handoff/task
equality only. It cannot prove historical monotonicity without consulting Git
history; history-aware enforcement is deferred. The project revision is the
revision of the configured graph and should be incremented when instructions
or commands change. Their own revisions remain informational in I1. The active
task is selected by the project graph but is not independently bound to the
project ID; transplant detection is also deferred.
