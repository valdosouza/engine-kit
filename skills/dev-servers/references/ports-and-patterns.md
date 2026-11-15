# Ports, background start, log watch and known patterns

**Scope**: method

Companion of [the dev-servers skill](../SKILL.md), sections 2 to 5. Fictional values:
`orders-api` on port 3000, `orders-web` on port 5050. The commands are the usual ones of
each platform; the case's notes hold the variant its machines need.

## Ports

| Platform | List what listens | Stop it |
|---|---|---|
| Windows (from a POSIX-style shell) | `netstat -ano \| grep ":3000"` - the process id is the last column of the `LISTENING` line | `taskkill //F //PID <pid>` |
| Windows (PowerShell) | `Get-NetTCPConnection -LocalPort 3000 -State Listen` - the `OwningProcess` column | `Stop-Process -Id <pid> -Force` |
| Linux, macOS | `lsof -nP -iTCP:3000 -sTCP:LISTEN` | `kill <pid>`, then `kill -9 <pid>` only if it is still there |
| A container publishing the port | `docker ps --filter publish=3000` | `docker stop <container>` |

Reading the list:

- `0.0.0.0:3000` and `[::]:3000` with the same process id are one process.
- A `UDP` line on the same number is a different service: leave it.
- A `TIME_WAIT` or `CLOSE_WAIT` line with process id 0 is not a listener; it clears by itself.
- After the stop, run the list command again. The step is done only when it prints nothing
  for the port.

## Background start

- One background process per service, started from its own folder:
  `cd "acme/api" && npm run dev` (the case's own start command, whatever the stack).
- Keep, per service: its name, its output file, its port, its ready signature.
- A port override through the environment (`PORT=3100 npm run dev`) works only when the
  service's configuration loader keeps a variable that is already set. Most loaders of
  `.env`-style files do; check the service's configuration code before relying on it, and
  say so when it was not checked.
- A service with no watch mode (a second API started once) is restarted by stopping and
  starting it again, never by touching a file.

## The log watch

- One watch over every output file: `tail -f -n0 <api.out> <web.out>`; `tail` prints a
  `==> file <==` header whenever it switches files, so each line is attributable.
- Filter for both kinds of line:
  - **ready**: the service's own line - `listening on`, `ready`, `compiled successfully`,
    `is being served at`, `Listening on`;
  - **error** (broad on purpose): `EADDRINUSE`, `address already in use`, `Error:`, `ERROR`,
    `Exception`, `error TS`, `Failed to compile`, `FAILED`, `Unhandled`, `Traceback`,
    `panic:`, and any line shaped like a stack-trace frame.
- A probe can replace or confirm the ready line: the port accepting a connection, or the
  health URL (`curl -fsS http://localhost:3000/health`) answering 200.
- Slow boots are normal: a first compile of a web front-end, a large type-check, a cold
  image pull. A quiet gap is not an error; an exited process is.

## Known patterns

| # | Signature | Cause | Fix | Stop and ask when |
|---|---|---|---|---|
| 1 | `EADDRINUSE` / address already in use on the service's own port | a process bound the port after the check, or the check missed it | find the process id, stop it, check free, restart from step 2 | the holder is not the project's |
| 2 | no new lines and the process has exited, after repeated bind failures | a file-watching runner crashed hard and stopped restarting | clear the port, start only that service again | it exits again with no error line |
| 3 | duplicate key / unique constraint in a start-up seed or migration, right after a restart | the old process was still running the same step | stop leftovers, restart from step 2 | it happens a second time - then it is data or a real bug |
| 4 | missing local configuration file; an example file exists | first run in this folder | copy the example, or write the local values from the case's notes | the example holds placeholders the service cannot boot with |

Not patterns - always to the owner: an unfamiliar stack trace; a type or compile error that
is not an obvious one-character slip; an error that names a table, a column or a migration
and suggests changing it; anything that would delete or rewrite data to make the boot pass;
the same pattern fixed twice in a row.

## Report shape

```text
orders-api   up   http://localhost:3000   GET /health -> 200   (ready line at 14:02:11)
orders-web   up   http://localhost:5050   "compiled successfully"
watch        running over 2 logs
```
