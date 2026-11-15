# Publish tools - a front's publish run across several repositories, prepared

**Scope**: method

A front that touched several repositories ends with the same run in each one: take secret
files out of version control, create the remote repository if it is missing, switch to the
front's branch, commit, push, open the pull request. `publish_plan.py` inspects every
repository of the front **read-only** and prints that run as exact commands, with the
guards it found and a summary table (T97). A person runs the commands; the tool runs none
of them. Python 3.8+, standard library only, runs under `python -I`. git, and svn as
"inspect and prepare the commit" (below).

## Files

| File | What it is | Technique |
|---|---|---|
| [`publish_plan.py`](publish_plan.py) | The command line below | T97 |
| [`publish.example.json`](publish.example.json) | A fictional config: four repositories, one per host kind | - |
| [`tests/`](tests/test_publish_plan.py) | `python -m unittest discover -s runtime/publish/tests -p "test_*.py"` from the kit root: throwaway git repositories (and an svn one, skipped with the reason when `svn` and `svnadmin` are not on PATH) under the system temporary folder | - |

## Prepare-only

Commits, pushes, merges, pull requests and repository creation are prepared by the agent
and executed by a human ([prepare-only](../../skills/change-gate/references/prepare-only.md),
T29; its harness twin is [HARNESS-PERMISSIONS.md](../guards/HARNESS-PERMISSIONS.md)). The
tool holds that line by construction:

- It runs **read-only** commands only. git: `rev-parse`, `branch --show-current`,
  `status --porcelain` with `--no-optional-locks` (not even the index stat cache is
  written), `ls-files`, `ls-tree`, `remote -v`, `rev-list --count` against the
  remote-tracking refs already on disk. svn: `info --xml`, `status -v --xml` (local, never
  `-u`). It never fetches and never contacts the host, so "ahead/behind" is as of the last
  fetch and "remote missing" means missing from `git remote -v`.
- It writes one file at most, the plan given by `--out`, refused inside the kit and inside
  every planned repository (a file there would change that repository's status).
- The tests check that a planned repository's status, index, refs, config and HEAD are
  byte-identical before and after a run.

The release word covers what was listed when it was given: the plan text is that list.

## Config

```json
{
  "front": "orders-refunds",
  "defaults": { "branch": "feature/orders-refunds", "base": "main", "host": "github" },
  "secret_patterns": [".env", ".env.*"],
  "secret_allowed": [".env.example"],
  "repositories": [
    { "name": "orders-api", "path": "../orders-api", "message": "feat: refund reason codes",
      "remote_url": "git@github.com:acme/orders-api.git", "pr_title": "Refund reason codes" },
    { "name": "orders-docs", "path": "../orders-docs", "host": "other", "base": "trunk",
      "remote_url": "https://git.example.invalid/acme/orders-docs.git", "message": "docs: refund reason codes" }
  ]
}
```

| Key (per repository; any of them may sit in `defaults`) | Default | Meaning |
|---|---|---|
| `path` | required | The working copy, relative to the config file's folder |
| `message` | required | The commit message; each paragraph becomes one `-m` |
| `branch` | required for git | The front's branch; the commit and the push go there |
| `name` | the folder name | The label in the plan; unique |
| `vcs` | `auto` | `auto`, `git` or `svn` (auto: the nearest `.git` or `.svn` at or above the path) |
| `base` | `main` | The branch the pull request targets |
| `remote` | `origin` | The remote name the push uses |
| `remote_url` | none | Used to add a missing remote (`other`), to derive the GitHub name and the compare URL, and checked against the existing remote |
| `host` | `none` | `github`: `gh repo create` and `gh pr create`, the compare URL as the fallback; `other`: the repository creation and the pull/merge request are manual steps; `none`: commit only, no push |
| `github_repo` | from `remote_url` | `owner/name` for `gh repo create` |
| `visibility` | `private` | Of a created repository |
| `pr_title` / `pr_body` | the message's first line / the whole message | Of the pull request |

Top level: `front` (a label), `secret_patterns` and `secret_allowed` (file-name patterns,
`fnmatch` on the base name; the defaults are shown above).

## Command

```text
python publish_plan.py --config FILE [--out FILE] [--shell posix|powershell]
```

| Option | Default | Meaning |
|---|---|---|
| `--config` | required | The JSON config above |
| `--out` | none | Also write the plan to this file; refused inside the kit and inside every planned repository |
| `--shell` | `posix` | The quoting of the prepared commands (single quotes both ways; `'` doubled for PowerShell) |

Exit codes: `0` every repository READY or NOTHING; `1` at least one BLOCKED, NEEDS-INIT or
ERROR (the others are still planned); `2` usage or config error.

## The guards

| Guard | Level | What the plan does |
|---|---|---|
| A secret file (`.env`, `.env.*`, not `.env.example`) **tracked** (in the last commit) | BLOCK | `git rm --cached -- <file>` first; the rest of the run is marked "waits for BLOCKED to clear" until a re-run finds it clean. The values are in history: rotate them |
| A secret file **staged** (in the index, not yet committed) | BLOCK | The same untrack command first |
| A secret file untracked and not ignored | WARN | Left out of every `git add`; add it to `.gitignore` |
| A secret file leaving the tree (staged deletion) | INFO | The commit removes it; history keeps it |
| An unmerged or conflicted path | BLOCK | Finish the merge first |
| Uncommitted changes | INFO | Listed by path; `git add -- <path> ...` names each one (ten per line), never `.`, `-A`, `--all` or `commit -a`; paths staged before the plan are named as such |
| Wrong branch: detached HEAD, or a branch that is neither the base nor the front's | WARN | The switch carries the changes over: check they belong to this front |
| Remote missing (host `github` or `other`) | WARN | Its creation is prepared before the push |
| Remote URL differs from `remote_url` | WARN | - |
| Behind the remote branch (as of the last fetch) | WARN | The push would be refused: integrate first |
| Not a working copy | NEEDS-INIT | `git init -b <base>`, then a re-run |
| The folder is missing, a command failed | ERROR | - |

The order of the commands: untrack secret files, create the remote, `git switch [-c]`,
`git add` by path, `git diff --cached --name-status` (a read: the staged list must match),
`git commit -m`, `git push -u`, `gh pr create` (or the compare URL, or a manual step).

**svn.** A working copy is inspected with `svn status -v --xml`; a versioned secret file
is untracked with `svn delete --keep-local`, one scheduled for addition with `svn revert`
(both BLOCK); unversioned files get `svn add -- <paths>`, missing ones `svn delete --`,
and the commit names every path (`svn commit -m <first paragraph> -- <paths>`). Branch,
base, remote and host are not used: the commit goes to the working copy's URL. A server
branch copy is out of scope.

## Example output

The fictional config of [`publish.example.json`](publish.example.json) (paths shortened):

```text
PUBLISH PLAN for orders-refunds - prepared only: nothing below was run; a person runs each command in order
shell quoting: posix | gh on this machine: found

== orders-api (git) [READY]
   path: /work/orders-api
guards
  INFO  uncommitted changes: 2 path(s), listed below
  INFO  on the base 'main'; the plan publishes on 'feature/orders-refunds'
changes
   M README.md
  ?? refund.py
commands
     cd /work/orders-api
   1 git switch -c feature/orders-refunds
   2 git add -- README.md refund.py
   3 git diff --cached --name-status
     # read: the staged list must match the paths above
   4 git commit -m 'feat: refund reason codes in the orders API' -m 'Adds the reason code to the refund endpoint.'
   5 git push -u origin feature/orders-refunds
   6 gh pr create --base main --head feature/orders-refunds --title 'Refund reason codes (orders-api)' --body '...'
     # skip it if a pull request for this branch is already open: the push updated it
     or open: https://github.com/acme/orders-api/compare/main...feature/orders-refunds?expand=1
     # without gh: open this page and create the pull request

== orders-db (git) [BLOCKED]
   path: /work/orders-db
guards
  BLOCK secret file staged: .env
  INFO  uncommitted changes: 2 path(s), listed below
  INFO  on the base 'main'; the plan publishes on 'feature/orders-refunds'
  WARN  remote 'origin' missing: its creation is prepared below
changes
  A  .env
  ?? seed.sql
commands
     cd /work/orders-db
   1 git rm --cached -- .env
     # take the secret file out of the index; the file stays on disk
  -- add the secret file names to .gitignore, then re-run publish_plan.py: the steps below wait for BLOCKED to clear
   2 gh repo create acme/orders-db --private --source . --remote origin (waits for BLOCKED to clear)
   3 git switch -c feature/orders-refunds (waits for BLOCKED to clear)
   4 git add -- seed.sql (waits for BLOCKED to clear)
   ...

SUMMARY
  repository      vcs  status   branch                            changes  remote    next
  orders-api      git  READY    feature/orders-refunds (on main)  2        present   run the commands
  orders-db       git  BLOCKED  feature/orders-refunds (on main)  2        missing   clear the BLOCK guards, re-run
  orders-docs     git  READY    feature/orders-refunds (on main)  1        present   run the commands
  orders-scripts  git  NOTHING  feature/orders-refunds (on main)  0        not used  -
TOTAL 4 repositories: 2 READY, 1 NOTHING, 1 BLOCKED
```

## How a skill uses it

- **Closing a front** ([`close-and-retain`](../../skills/close-and-retain/SKILL.md)): the
  closing writes the config from the front's repositories and messages, runs the tool with
  `--out` into the ticket folder, and puts the plan in the closing record's prepared
  commands. A BLOCKED repository is reported, never worked around.
- **The change gate's prepare-only hand-over**
  ([`change-gate`](../../skills/change-gate/SKILL.md),
  [prepare-only](../../skills/change-gate/references/prepare-only.md#2-how-a-prepared-operation-is-handed-over)):
  the plan is the table of prepared operations, one block per repository, in execution
  order. The release word covers the plan as printed; after a person runs it, the agent
  re-runs the tool and reads the result (NOTHING, or what is left), never repeating a
  command itself.

## What stayed in the case

The script this comes from also initialized repositories, pushed and opened pull requests
itself, with the repository list, the branch name and the messages written into it. The
list and the messages are now the config; every write is a prepared line. Its owner prefix
for new repository names is the case's convention: `github_repo` names it per repository.
