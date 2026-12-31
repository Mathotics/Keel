---
name: worktree
description: Creates a Keel ticket worktree with .dev/deploy-worktree, moves the agent into that worktree, and continues the work there. Use when starting a KEEL ticket, creating a worktree, or when the user asks to work on a new branch in its own checkout.
---

# Worktree

Start ticket work in a dedicated git worktree, then keep working from that checkout.

Branch from `main`. Name the branch after the Keel key, for example `KEEL-45`. One ticket per branch. If no key is known, ask. Do not invent one.

See [Contributing](../../../.github/CONTRIBUTING.md) and [Worktree-local development database](../../../docs/adr/worktree-local-database.md).

## Create the worktree

If this checkout is already the worktree for that key, stay here and do the work.

Otherwise run the deploy script for this shell from the current Keel checkout. The script can start from a linked worktree; it continues from the main repository, fetches `origin/main`, creates the branch, onboards the new checkout, and gives it a private database.

```powershell
.\.dev\deploy-worktree.ps1 KEEL-45
```

```bat
.dev\deploy-worktree.bat KEEL-45
```

```bash
./.dev/deploy-worktree.sh KEEL-45
```

The new worktree path is `<main-repository>.worktrees/<branch>`, beside the main checkout. For `A:\...\Keel` that is `A:\...\Keel.worktrees\KEEL-45`.

Do not pass `--agent-command`. This agent continues after the move. Pass `--empty-database` only when the user asks for an empty worktree database.

If the script fails, stop and report the error. Do not create the worktree by hand.

## Move into the worktree

As soon as the script succeeds, call `move_agent_to_root` with the new worktree's absolute path. Do that before editing files, running tests, or starting the server.

After the move:

- Treat the new worktree as the workspace root
- Use that checkout's `.venv`
- Set `PYTHONPATH` to that checkout's `src` when a command needs it
- Leave the previous checkout alone

Then continue the user's requested work in the new worktree.

## Cleanup

Remove a finished worktree only when the user asks:

```powershell
.\.dev\delete-worktree.ps1 KEEL-45
```

Prune merged worktrees only when the user asks:

```powershell
.\.dev\prune-worktrees.ps1 --dry-run
```
