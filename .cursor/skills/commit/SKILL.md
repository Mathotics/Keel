---
name: commit
description: Creates git commits in the Keel repository using the safety protocol, parallel status/diff/log gathering, a KEEL-key sentence message, and HEREDOC-style message passing. Use when the user asks to commit, create a git commit, stage and commit, or write a commit message for current changes. Do not use for push, PR creation, or amend unless the user explicitly asks.
---

# Commit

This skill is the Keel copy of the commit guide. Follow it for every commit in this repository.

Create a git commit only when the user explicitly asks. If it is unclear whether they want a commit, ask first. Do not commit as a side effect of other work.

## Safety

- NEVER update git config
- NEVER run destructive/irreversible git commands (`push --force`, `hard reset`, etc.) unless the user explicitly requests them
- NEVER skip hooks (`--no-verify`, `--no-gpg-sign`, etc.) unless the user explicitly requests it
- NEVER force-push to `main`/`master`; warn if they request it
- Avoid `git commit --amend` unless ALL of:
  1. User explicitly requested amend, OR the commit SUCCEEDED but a pre-commit hook auto-modified files that need including
  2. HEAD commit was created by you in this conversation (verify with `git log -1 --format='%an %ae'`)
  3. Commit has NOT been pushed ( `git status` shows the branch is ahead)
- If commit FAILED or was REJECTED by a hook, NEVER amend — fix the issue and create a NEW commit
- If already pushed to remote, NEVER amend unless the user explicitly requests it (requires force push)
- NEVER use git commands with `-i` (`git rebase -i`, `git add -i`)
- NEVER commit secrets or local runtime files: `.env`, API tokens, `*.db`, `.local/`, `*.keystore`, `mobile/google-services.json`, `mobile/node_modules`, `mobile/android`, and similar. Warn if the user asks to commit those files
- Do NOT push unless the user explicitly asks. A merge to `main` deploys production
- If there are no changes to commit, do not create an empty commit

## Gather context in parallel

Run these together before drafting the message:

1. `git status` — untracked and staged/unstaged files
2. `git diff` — staged and unstaged changes that will be committed
3. `git log` — recent messages, so the new message matches this repo's style

Do not run extra exploratory commands beyond these git commands unless needed to finish the commit.

## Draft the message

Write the subject as one sentence that says what the change does and why it was worth doing, starting with the Keel key. See [Contributing](../../../.github/CONTRIBUTING.md).

```
KEEL-45 Add a contribution guide and pull request template so a change has one checklist from ticket to deploy.
```

- Take the key from the branch name, the ticket the user named, or the current work. If no key is known, ask. Do not invent one
- Match the verb to intent: **Add** = wholly new; **Update** = enhancement to existing; **Fix** = bug fix. After the key, capitalize that verb as in recent `git log` subjects
- Focus on **why**, not a file list
- Keep a second sentence only when the first cannot carry the reason

## Commit sequence

1. Stage relevant untracked/changed files (do not stage secrets or local runtime files)
2. Commit with the message passed via a heredoc-style literal so formatting is preserved
3. Run `git status` after the commit to verify success

`git commit` runs the pre-commit hooks, including unit tests. A green commit is not yet a green `poe check`.

**Bash / Git Bash:**

```bash
git commit -m "$(cat <<'EOF'
KEEL-45 Add a contribution guide and pull request template so a change has one checklist from ticket to deploy.

EOF
)"
```

**PowerShell:**

```powershell
git commit -m @"
KEEL-45 Add a contribution guide and pull request template so a change has one checklist from ticket to deploy.

"@
```

If a pre-commit hook fails, fix the issue and create a **new** commit. Do not amend unless the amend conditions above are fully met. If a hook auto-modified files and the amend conditions are met, include those files in the amend.
