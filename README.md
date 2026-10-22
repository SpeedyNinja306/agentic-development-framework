# Agentic Development Framework

This repository is the v0.1 reference project for a technology-neutral,
repository-local agentic development framework. The framework keeps durable
project truth in small records, gives work an explicit contract, and treats
validation evidence rather than an agent's claim as the basis for completion.

I1 contains only the core-format vertical slice: five Markdown/TOML records,
a deliberately narrow contract profile, deterministic validation, and tests.
It does not execute project commands or implement lifecycle automation,
evidence capture, skills, adapters, MCP, orchestration, or external services.

## Requirements

- Python 3.11 or newer
- Git for versioning the repository; the validator itself uses only Python's
  standard library

## Validate

From this repository root:

~~~text
python -m agentic_framework validate
python -m agentic_framework validate starter
python -m unittest discover -s tests -t .
~~~

The validation command never changes framework records or executes entries from
`.agentic/commands.md`; normal Python imports may create ignored bytecode cache
files. Exit status 0 means valid records, 1 means validation failures, 2 means
invalid CLI usage, and 3 means an unexpected internal error.

## Records

`AGENTS.md` is a small bootstrap router. Canonical project truth lives in the
five records named by `.agentic/project.md`: project charter/index, project
instructions, development commands, active task contract, and handoff/status.
See `docs/artifact-formats.md` and `docs/validation-profile.md` for the exact I1
surface and its limits.

The `starter/` directory is a template overlay and an in-checkout validation
fixture, not a standalone distribution. Its declared validation command assumes
`agentic_framework` is available on Python's module path. Packaging and an
initializer are later increments.
