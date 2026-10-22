+++
format = "agentic-commands/v0.1"
revision = 1

[[commands]]
id = "validate"
argv = ["python", "-m", "agentic_framework", "validate"]
cwd = "."
timeout_seconds = 120
allowed_exit_codes = [0]
side_effects = "local"
+++

# Development commands

## Usage

Replace or extend the declarations with argument-vector commands for this
project. Do not turn them into shell command strings.

## Command policy

Declarations are not authority to execute commands. I1 only validates them.
