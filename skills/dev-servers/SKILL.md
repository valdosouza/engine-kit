---
name: dev-servers
description: Use when local services must be started, restarted or brought back ("start the API and the web app", "restart the dev servers", "the backend is down again") - frees each port first, starts every service in the background, watches the logs until each says it is up, fixes known boot failures or stops and asks.
---

# Skill: Dev servers (free the ports, start in the background, watch until up)

**Scope**: method
**Maturity**: candidate

Ran in one case, for several local services of a new web line, across many sessions;
optional: a case with a single service started by hand does not need it.

**When to use**: a session needs the local stack running before it can test, demo or walk
a change; "start the API and the front-end", "restart everything", "the server died after
the last change", "bring the services back after the reboot". Any stack and any number of
services - an API, a web front-end, a worker, a local database container.
**Not for**: checking a change in the running application
([`browser-verification`](../browser-verification/SKILL.md) - it starts after this skill
reports the services up); deploying to a shared or hosted environment (a release, prepared
for a human); a failure that touches data or schema destructively
([`disposable-proof`](../disposable-proof/SKILL.md), and the owner); the build of a
compiled product (the [`build-analyst`](../../agents/build-analyst.md)).
**Real origin**: case zero - the modernization of a legacy business application. Its new
web line had an API, a second service and a web front-end, restarted at the start of most
coding sessions. The rules are the corrections of those restarts: a process left over from
an earlier session still held a port, so the new start failed or, worse, answered with the
old code; a file-watching runner crashed after repeated bind failures and never restarted
by itself; a start-up seed step failed once on a duplicate key because the old process was
still shutting down; a first boot in a fresh folder had no local configuration file. The
session's resume notes list the services, their ports and their health URLs, and point at
this skill to bring them up.
**Works with**: [`browser-verification`](../browser-verification/SKILL.md) (after the
services are up), [`change-gate`](../change-gate/SKILL.md) (a boot failure that is a real
bug becomes a change), [`retain-knowledge`](../retain-knowledge/SKILL.md) (a new failure
pattern and its fix are retained in the case's notes).
**Detail**: [references/ports-and-patterns.md](references/ports-and-patterns.md) (port
commands per platform, background start, the log watch, the failure-pattern table in full).
**Changelog**: 2026-11-15 - first version, from case zero's local service restarts.

---

## The principle

Starting services is a **supervised loop**, not a fire-and-forget command: the agent does
what a person staring at the terminal would do - clear what is in the way, start, read the
logs while they boot, react to the first error. Two rules carry the rest:

- **Every port is cleared every time.** A stale process from an earlier session is the most
  common failure, and checking is cheap.
- **Silence is not success.** A service is up only when it says so (its own ready line) or
  its port or health URL answers. A quiet log is a service still booting, or a dead one.

| Term | Meaning |
|---|---|
| Service | one thing to run: a name, a working folder, a start command, a port (optional - a worker may have none), a ready signature |
| Ready signature | the line the service logs when it can take requests ("listening on", "ready", "compiled successfully"), or its health URL answering |
| Error signature | a line that means the boot failed: an address-in-use error, `Error:`, `Exception`, `Traceback`, `Failed to compile`, a stack trace |
| Known pattern | a failure whose cause and fix are already written in the pattern table |
| Resolution mode | what the agent is in from the first error signature until the service is up again or the owner has been asked |

## Inputs

| Input | Example (fictional) | If missing |
|---|---|---|
| The services | `orders-api` in `acme/api`, `npm run dev`, port 3000; `orders-web` in `acme/web`, port 5050 | infer from the project (a dev script, a compose file, the run notes) and confirm back in one line; else ask once, all at once |
| Ready signature per service | `listening on port 3000`; `GET /health` -> 200 | read the service's start-up code or its last log; else ask |
| Port overrides | `PORT=3100` for a second copy | check that the service's configuration loader honours an already-set variable before relying on it |
| The case's notes on local configuration | the real local config differs from the example file | ask before copying an example file |

## 1. Know what must run

When the request names every service with its folder, command and port, go on. Otherwise
infer what the project shows and **confirm it back in one line** ("Starting `orders-api`
with `npm run dev` on 3000 and `orders-web` on 5050 - right?"). When nothing can be
inferred, ask for all services in one message, never one question at a time. Keep the
list - name, folder, command, port, ready signature - for every later step.

## 2. Free every port, every time

For each service with a port, unconditionally:

1. List what listens on the port (commands per platform in
   [the reference](references/ports-and-patterns.md#ports)). An IPv4 and an IPv6 line for the
   same process id are one process; a UDP line on the same number is another service and is
   left alone.
2. Stop the listening process.
3. **Check again that the port is free** - never assume the stop worked.

A port held by something that is clearly not this project's (a system service, another
user's process) is not stopped: ask.

## 3. Start each service in the background

- Start each service from its own folder with the agent's background-run facility, one
  background process per service, and keep the path of each process's output.
- Wait until every start call has returned its output path before watching.
- An environment override for the port is used only after confirming, in the service's own
  configuration code, that a variable already set is not overwritten by its config file.

## 4. Watch every log, together, until each is up

- One watch over all output files at once (a multi-file tail whose headers say which file a
  line came from, through the agent's monitoring facility), filtered for both the ready
  signatures and a **broad** set of error signatures - do not narrow the net to save noise.
- A long quiet gap alone is not a failure: a first compile, a large type-check or a cold
  image pull takes minutes. React only to an error signature or a process exit.
- A service counts as up only on its ready signature or a probe of its port or health URL
  that answers.
- **The first error signature in any log switches to resolution mode at once** - do not wait
  for the other services to finish booting.

## 5. Resolution mode - fix a known pattern, or ask

1. Read the log **around** the error: several lines before and after, the whole stack trace.
   One matched line rarely explains a boot failure.
2. Match it against the known patterns (full table in
   [the reference](references/ports-and-patterns.md#known-patterns)):

| Signature | What is happening | Fix |
|---|---|---|
| Address already in use on the service's port | something bound the port after step 2, or step 2 missed it | stop it, check the port is free, restart from step 2 |
| The process has exited and logs nothing, often after repeated bind failures | a file-watching runner crashed hard and will not restart by itself | do not wait; clear the port, start that service again |
| A duplicate-key or unique-constraint error in a start-up seed or migration, right after a restart | a race with the old process still shutting down, not a data problem | stop any leftover process, restart from step 2; a second occurrence is no longer this pattern |
| The service needs a local configuration file that does not exist, and an example file does | first run in this folder | copy the example (or the values the case's notes give for local runs), restart from step 2 |

3. After a fix, **restart the affected service clean from step 2** - never just resume
   watching.
4. **Anything else stops the loop and goes to the owner**: an unfamiliar stack trace, what
   looks like a logic bug, a compile error that is not an obvious one-character slip,
   anything touching schema or data destructively, anything the agent is not sure of. Quote
   the log excerpt (not one line), say plainly what is not understood, and ask how to go on.
   A guessed fix can hide the real problem and make it harder to reproduce.
5. A pattern fixed twice in a row for the same service is no longer "transient": stop and ask.

## 6. Report, and keep watching

- When every service has shown its ready signature and no error signature has appeared
  since, report: each service up, with its local URL (`http://localhost:<port>`) and the
  health probe that answered.
- When the owner is about to test interactively, keep the watch running: a hot-reload crash
  or a failing request is flagged when it happens, not when someone asks.
- A new failure pattern that was understood and fixed (with the owner, when it was not
  known) is written to the case's notes and, when it is general, proposed for the pattern
  table here ([`retain-knowledge`](../retain-knowledge/SKILL.md)).

## Anti-patterns

| Seen | Why it fails | Instead |
|---|---|---|
| Starting without checking the ports "because nothing should be running" | a stale process answers with old code or makes the start fail | step 2 every time, for every port |
| Assuming the stop worked | the old process outlives the command; the start fails later and looks unrelated | check the port again after stopping |
| "No errors scrolled by, so it is up" | a dead or still-booting service is silent too | the ready signature or a probe that answers |
| Filtering the log for one error word | the real failure prints something else and is missed | the broad error net, read in context |
| Waiting for a crashed watcher to recover | some watchers never restart after repeated failures | clear the port and start that service again |
| Retrying the same "transient" fix in a loop | a real bug hides behind the retries | two in a row stops the loop and goes to the owner |
| Guessing a fix for an unfamiliar stack trace | masks the cause; may damage data | quote the excerpt, say what is unclear, ask |
| Copying the example config over a real local config | loses the case's local values | copy only when the real file is missing; use the case's notes for local values |
| Stopping a process that is not the project's | breaks another user's or the system's service | ask |

## Checklist before the hand-off

- [ ] Every service listed with folder, command, port and ready signature; confirmed in one line.
- [ ] Every port listed, cleared and checked free again before the start.
- [ ] Every service started in the background; every output path in hand.
- [ ] One watch over all logs, with ready and broad error signatures.
- [ ] Every service up by its ready signature or a probe - none by silence.
- [ ] Each error either fixed by a known pattern and restarted clean, or quoted to the owner.
- [ ] Report with the URLs; the watch left running when the owner is about to test.
