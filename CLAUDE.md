@AGENTS.md

## Claude Code only

- Shared settings, permissions and hooks live in `.claude/` (versioned);
  personal ones go in `.claude/settings.local.json` (gitignored).
- Guardrails come from the `core@working-bee` plugin (the author's
  marketplace), configured in `.claude/working-bee.json`: it blocks reading
  or editing `.env*` and keys, edits to migrations already on `main`
  (`frozen_paths`), commits and pushes on `main`, force pushes to it,
  skipping pre-commit and admin merges; it asks before other force pushes,
  `reset --hard`, and any change to `.claude/settings*.json`, `.claude/hooks/`
  or `.claude/working-bee.json`. Its SessionStart brief prints the branch,
  open PRs and points to `docs/plan/README.md`.
- Project hook: `ruff_on_edit.py` fixes and formats edited Python files.
- The `typescript@working-bee` plugin runs the module's ESLint on each edited
  JS/TS file (today only `frontend/` configures it) and adds `/typescript:test`.
- Skill `e2e-local` (`.claude/skills/`): the local end-to-end check with
  screenshots. Skill `dependabot-triage`: CI status and failure logs of the
  open Dependabot PRs (script), then merge, fix or propose ignore rules.
  Skill `refactor-slice-pr`: one refactor or tests-first slice end to end
  (red/green capture, CI wait and merge-on-green are a script).
  Subagent `architecture-reviewer` (`.claude/agents/`): reviews
  a diff against the architecture rules; run it before merging
  backend or scrapers changes.
- Permissions deny `WebFetch` on Amazon domains (no Amazon scraping). Shell
  commands like `curl` are not covered by that rule.
- Instructions (`AGENTS.md`) can be ignored; hooks and permissions are
  enforced by Claude Code. GitHub branch protection on `main` applies to
  everyone.
- `git push` is allowed without asking: the `core` guardrails and the branch
  protection already stop pushes to `main` and force pushes. `gh pr merge`
  is allowed too: branch protection requires the four CI checks (admins
  included) and the `core` guardrails block admin merges. Merge only when CI is
  green (and, for a feature or bug fix, once the author approved its
  tests); fix CI first when it is red.
- **Tests first:** after writing the tests of a slice, stop and wait for the
  author's review before writing production code (`AGENTS.md`, *Tests
  first*). For a review after the fact, use `/code-review` with a focus on
  whether the tests check behavior or just mirror the implementation.
- **Automate what repeats.** When a task is done by hand again and again
  (same commands, same lookups, same checklist), propose turning it into a
  skill, hook, subagent or permission, and say which model fits (Haiku for
  mechanical steps, Sonnet for reviews, the main model for design). Only
  for something already repeated here (YAGNI); propose, don't just add it.
