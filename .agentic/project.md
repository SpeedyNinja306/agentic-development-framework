+++
format = "agentic-project/v0.1"
id = "agentic-development-framework"
revision = 1
default_mode = "standard"
configuration_state = "approved"

[artifacts]
instructions = ".agentic/instructions.md"
commands = ".agentic/commands.md"
task = ".agentic/task.md"
handoff = ".agentic/handoff.md"
+++

# Agentic Development Framework

## Purpose and success criteria

Provide a small, technology-neutral framework that makes agent-assisted work
more reliable through repository-local truth, explicit tasks, deterministic
validation, evidence-based completion, and clear handoffs.

## Boundaries and non-goals

The framework must not prescribe application architecture, language, database,
test library, cloud, branching, or deployment. I1 is only the core-format
vertical slice and does not include command execution, skills, adapters, MCP,
or orchestration.

## Canonical sources

This index names the five live records. Format contracts in `contracts/` and
the behavior documented in `docs/` define the I1 validator surface.

## Constraints

The core requires Python 3.11+ and the standard library. Human-authored records
remain Markdown with small TOML frontmatter. Validation must be deterministic,
read-only, and honest about unsupported behavior.
