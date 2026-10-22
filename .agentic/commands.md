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

[[commands]]
id = "test"
argv = ["python", "-m", "unittest", "discover", "-s", "tests", "-t", "."]
cwd = "."
timeout_seconds = 300
allowed_exit_codes = [0]
side_effects = "local"
+++

# Development commands

## Usage

Run commands as argument vectors from the declared repository-relative working
directory. I1 validates these declarations but never executes them.

## Command policy

Only an explicitly authorized human or later command-runner may execute a
command. The side-effect label is descriptive in I1 and does not grant
permission.
