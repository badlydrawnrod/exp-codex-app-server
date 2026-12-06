# exp-codex-app-server

Examples for using the Codex app server from Python.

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
