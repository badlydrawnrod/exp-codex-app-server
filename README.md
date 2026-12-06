# exp-codex-app-server

Small experiments with the Codex app-server Python SDK. These scripts are
exploratory examples, not a supported package or production tool; APIs and
behavior may change or break.

Each script explores a specific idea. They are not intended to form a unified
application or a stable interface.

## Review a repository with bundled skills

The review script accepts the repository to review as a positional argument. It
loads the Grug and Skeptic skills relative to the script, so the skills stay the
same regardless of your current directory.

```bash
uv run --project /path/to/exp-codex-app-server \
  /path/to/exp-codex-app-server/hacks/use_skills_pydantic.py \
  /path/to/repository-to-review
```

The target repository is used as the Codex thread's working directory.
