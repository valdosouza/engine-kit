# Engine Kit

**An open method for AI-assisted software work in software houses: the owner decides, the
AI organizes and builds behind gates, and every lesson is kept.**

**Version**: 0.9.0 - 35 skills, 13 agents, 17 runtime tool groups, 28 templates, 164 registered techniques
**Scope**: method
**License**: [Apache-2.0](LICENSE) - free to use, adapt and redistribute, commercially too

---

## Why this exists

AI coding assistants write code fast. What a software house loses on the way is control:
decisions made in a chat and forgotten, knowledge that lives in one person's head or in
the assistant's memory, a legacy system nobody can explain, and every new client starting
from zero.

Engine Kit is the method and the tooling that keep AI-assisted work **governed and
cumulative**. It does not replace your assistant - it tells the assistant how to work in
your company:

- **The business owner decides.** The AI gathers evidence, organizes options and
  recommends; every choice between valid alternatives is a numbered question, and the
  answer becomes a permanent, traceable decision.
- **Nothing irreversible happens on its own.** Commits, pushes, deploys and publications
  are prepared as exact commands; a person runs them, after a release word.
- **Knowledge lives in a versioned base, not in a chat.** Every session leaves its
  findings, decisions and processes in the knowledge base, so the next session - human or
  AI - starts from what is known.
- **The method improves itself.** A lesson learned on one project becomes a technique,
  a skill or an agent, and the next client gets it ready to use.

It was distilled from real work - the modernization of a legacy business application and
the knowledge base of a large multi-developer product team - and it carries no content
from either of them.

## Who it is for

- **Software houses** that modernize a legacy application, start a new product, or run
  many projects and clients at once.
- **A solo owner** who wants AI sessions to code unattended between decisions, without
  losing track of what was decided and what is done.
- **A team** that wants one shared method, one knowledge base layout and the same gates
  for every developer and every AI tool.

## What you get

| Area | What the kit gives you |
|---|---|
| **The vessel** | A knowledge base layout per company: tool-neutral `AGENTS.md` rules with thin adapters per AI tool, projects and areas, generated indexes and ledgers, a scope mark that keeps method and client content apart |
| **Legacy assessment** | A faithful photograph of an existing system with file and line evidence, hypotheses settled one at a time, rules extracted as data, process maps of what the code really does |
| **Greenfield framing** | From an owner's draft to requirements, decision rounds and a closed prompt a coding session can start from |
| **Decisions** | Numbered decision registers per project, one question per message with evidence and a recommendation, a release word that gates every irreversible act |
| **The change cycle** | One change through plan, spec or test-first modes; a literal STOP before code; worktrees per front; an execution card that refuses work nobody decided |
| **Verification** | A test gate with a baseline diff, a Socratic risk review, an adversarial review, every finding turned into a permanent probe, the owner's walk-through, browser checks |
| **Close and retain** | One closing step per work item that writes back decisions, logs with evidence, reusable rule cards and the lessons for the kit |
| **Portfolio governance** | For an owner with several projects: an evidence-driven work tree whose state nobody types, a decision stock per milestone with a traffic light, one yes per batch, a generated day queue and panel |
| **Hygiene and guards** | Secret protection, encoding and revert guards, a leak check that keeps client names out of shared material, prepare-only publishing across repositories |
| **Self-improvement** | A product journal, a technique register with honest maturity labels, an evaluation loop for changes to the method itself |

## How it works

```text
   assess the legacy            distill the            the owner decides in
   (or frame the new) -------> concepts --------> numbered rounds (KEY#N)
                                                          |
                                                          v
   retain every lesson <---- verify behind <---- build in composable pieces,
   in the knowledge base      the gates           one change at a time, STOP + go
          |
          +-----> the next project and the next client start from here
```

The loop keeps a **human in command**: the AI organizes, evidences and suggests; the owner
decides; every decision is a permanent record traceable down to the line of code.

## Principles

1. **The owner decides.** Fixing an objective error is not deciding. A choice between valid
   options is a question with evidence, closed options and one recommendation.
2. **Source or "not found".** No claim about how a system works without a source in its
   code or in a recorded decision.
3. **The base is the record.** Not the assistant's memory, not a chat history.
4. **Prepare-only for the irreversible.** The AI prepares the exact command; a person runs it.
5. **Client content never crosses companies.** Only the method travels; each case keeps a
   deny-list of its own names outside the kit, and the lint checks it.
6. **Honest maturity.** Every piece says whether it has run in two real cases, one, or none.

## Quick start

1. **Install the plugin** (Claude Code). Add this repository as a plugin marketplace, then
   install the kit:

   ```text
   /plugin marketplace add <owner>/engine-kit
   /plugin install engine-kit@engine-kit
   ```

   The skills trigger on their own when a request matches them. With another AI tool, the
   same files work as plain prompts: the root `AGENTS.md` points the tool to them, and
   [`runtime/sync-skills.ps1`](runtime/sync-skills.ps1) links the skills into its folder.
2. **Follow [INSTALLATION.md](INSTALLATION.md).** Choose the track (legacy or greenfield),
   the team profile (solo or team) and the adoption level, then run Day 1: the knowledge
   base, its rules, its index and the census of what you already have.
3. **Pick your working language.** The kit is written in English; your knowledge base,
   decisions and documents are written in the language your company chooses, fixed once in
   its `AGENTS.md`.

**Requirements**: an AI coding assistant; Python 3.8+ (standard library only); git or svn.
Optional: PowerShell (a few Windows-first scripts), Node.js 18+ with Playwright (the
headless browser runner), the pinned code-graph tool (large legacy code bases).

**Success on day one** is small on purpose. On a legacy: one full cycle - assess,
conceptualize, decide, retain - on one pilot unit, everything recorded in the base. On a new
product: one front from the draft to delivery, with its decisions recorded.

## Adopt it in levels

Nobody gets every piece on day one. Each piece sits in one level, as core or as
situational, and you move up when a trigger is met
([docs/ADOPTION-LEVELS.md](docs/ADOPTION-LEVELS.md)).

| Level | When | What it turns on |
|---|---|---|
| **1 Essential** | Day 1, any project | the vessel, the scope mark, decision rounds, the conceptual guardian, the retention chain, git security, save and resume |
| **2 Governed** | from the first front | the living front prompt, the change gate, the test gate, the delivery gates, the single closing, episodic logs with evidence |
| **3 Scale** | a large base or legacy, more than one person, or several projects | code graphs and retrieval, the memory index, consolidation and cards, fences, hooks, portfolio governance, the feedback loop |

## What's inside

### Skills

Each skill is a fixed procedure in the Claude Code plugin format
(`skills/<name>/SKILL.md`), and still works as a plain prompt in any other tool.
**Maturity** is defined in [docs/MATURITY.md](docs/MATURITY.md): `proven` (two real
cases), `operating` and `candidate` (one case; candidate is optional), `design` (never
run in a real case yet - a proposal, labelled as such).

| Skill | Phase | Maturity | Core function |
|---|---|---|---|
| [`kb-setup`](skills/kb-setup/SKILL.md) | Phase 0 | proven | Build and keep the vessel: tool-neutral `AGENTS.md` + thin adapters, the domain-area model, mechanical placement, people are not roles, client specifics behind pointers, open-question onboarding |
| [`assess-legacy-repo`](skills/assess-legacy-repo/SKILL.md) | Phase 1 | operating | Faithful photograph of the legacy (file:line, nine sections, index first in large repos); claims from documents, owners and agents kept as hypotheses validated one per turn into a new version of one analysis document; deterministic re-check of agent readings; read-only data probes; 14 lessons |
| [`official-source-archive`](skills/official-source-archive/SKILL.md) | Phase 1 | candidate | Archive each external norm as published, with a hash and a text copy; close every check as CONFIRMS / ADJUSTS / OVERTURNS / NOT OFFICIAL with file, page and line; the document format is an error source |
| [`frame-greenfield`](skills/frame-greenfield/SKILL.md) | Phase 1 (greenfield) | operating | Frame a new product from a draft: organise it as it is with warning marks, Round 0, requirements from the document (FR/NFR/BR, Given-When-Then, TC-P/N/B/R), every draft item given a destination, the closed prompt a front starts from |
| [`conceptual-guardian`](skills/conceptual-guardian/SKILL.md) | Phase 2 | proven | Distill concepts: lego pieces, not scale models (scale-model test, triggering fact); occupied words; nature by presence vs process by act; third-party voice vs our own effect; transaction-aware piece; a decision with a condition becomes a delivery check |
| [`migration-direction`](skills/migration-direction/SKILL.md) | Phase 2 | candidate | The retiring system adapts, never the target: business keys re-index, else the target issues the id and the legacy keeps it; legacy state is one mirror event; a not-synced dependency error makes the send order heal itself |
| [`decision-rounds`](skills/decision-rounds/SKILL.md) | Phase 3 | proven | The business owner decides; decisions are `KEY#N` (project or front namespace), permanent, traceable in the code; the assumption ledger and the owner's release word; optional business-rule files with a rule gate |
| [`review-pack`](skills/review-pack/SKILL.md) | Phase 3 | operating | Prepare a change request for its review meeting so discovery happens before it: brief + implementer context, one owner file per content type, answers read back verbatim and registered as decisions |
| [`front-protocol`](skills/front-protocol/SKILL.md) | Change | operating | Run a front (epic) from one living prompt with a size budget and annexes per executed wave; negative knowledge; session save and resume; worktree per front; ownership partition |
| [`change-gate`](skills/change-gate/SKILL.md) | Change | operating | One change, three modes (plan / spec / test first): shared intake, pipeline gate, code gate with a literal STOP and the owner's go logged, single pass, anti-patch, divergence-point debugging, contract first, prepare-only |
| [`test-gate`](skills/test-gate/SKILL.md) | Verify | operating | Test plan mandatory with an exempt line, baseline-diff gate (warn-only first), test-evidence integrity, coverage completion; dependency-levelled tests as design |
| [`delivery-gates`](skills/delivery-gates/SKILL.md) | Verify | operating | After green tests: Socratic review score, adversarial review with no high or critical finding, every finding a permanent probe, the owner walks the real app |
| [`fences`](skills/fences/SKILL.md) | Verify | operating | Fence an invariant that drifts silently: one source list, static scan, read-only live test, boot alarm, publish script that stops, refusal at the API |
| [`disposable-proof`](skills/disposable-proof/SKILL.md) | Change | operating | Prove seeds and schema in a throwaway copy before the real one; cutover window with a rehearsed runbook, entry criterion and abort path |
| [`mold-factory`](skills/mold-factory/SKILL.md) | Change | operating | Two hand-written pieces become molds; parallel agents generate the family from the mold, the real schema and non-negotiable rules; the conductor verifies on disk and owns the shared files |
| [`backport`](skills/backport/SKILL.md) | Change | candidate | Carry selected revisions to another maintained line: a comparison folder per revision, the isolated diff from the matching line, fixed apply order, each file validated before the next; git or svn, commits prepared |
| [`browser-verification`](skills/browser-verification/SKILL.md) | Verify | operating | One engine-agnostic spec run in the built-in browser, the user's Chrome or a headless runner; PASS / FAIL / BLOCKED / MANUAL with literal read-back; login is always human |
| [`result-review`](skills/result-review/SKILL.md) | Verify | operating | Review the result, never one revision alone; file:line findings with a failure scenario; open / acknowledged / resolved handshake; revision forensics names the culprit; exit tests and dry runs prove a process on a real item |
| [`close-and-retain`](skills/close-and-retain/SKILL.md) | Close | operating | One closer per work item: closing record and tracker text (a sanctioned write follows a five-step protocol, never a comment), the retention chain with card decisions, fix and tests packaged as two commits (fix first), the deliverable gate, then the close script; prepare-only |
| [`retain-knowledge`](skills/retain-knowledge/SKILL.md) | Continuous | proven | What to retain and where (decisions, logs, cards, pipelines, settings), and the chain in the same task: index and registry, root rules only on a workspace change, claims compared, a card decision for every fact >= 0.8, the consolidation flag, SUPERSEDED marks; ends with the deliverable gate and the close script |
| [`memory-engineering`](skills/memory-engineering/SKILL.md) | Continuous | operating | Memory as an architectural capability: classes mapped to stores (cards are the semantic layer), episodic logs with typed claims, before/after-action loops, pipeline gate, the consolidation cycle (one area, evidence links to every log, flag flipped last) |
| [`archive-card`](skills/archive-card/SKILL.md) | Continuous | operating | One reusable rule per file from facts at 0.8 or more: the card decision at every closing and cycle (new / strengthen / no card), strengthen instead of duplicating, supersession without deletion, time-minted ids, VCS-neutral provenance |
| [`weekly-report`](skills/weekly-report/SKILL.md) | Continuous | candidate | One person's week for the planner, from evidence only: commits by the author field, tracker changes dated by the change date; done = worked and handed over, pending with the person's own time estimate; prepare-only (the person sends it) |
| [`portfolio-governance`](skills/portfolio-governance/SKILL.md) | Continuous | candidate | One owner, several projects: an evidence-driven work tree per project whose state nobody types, a decision stock per milestone with a traffic light, one yes per batch, the blocker as the only way back to the owner, a generated day queue and panel, a project board and three queues (execution, decision, dependency) whose copied prompts open each session under a lock; it measures, orders and asks, never decides |
| [`dev-servers`](skills/dev-servers/SKILL.md) | Continuous | candidate | Start or restart local services: free each port first, start every service in the background, watch the logs until each is up, fix known boot failures or stop and ask |
| [`encoding-safe-edit`](skills/encoding-safe-edit/SKILL.md) | Continuous | candidate | Edit or repair a source file kept in a legacy code page: detect its encoding from the bytes, edit at the byte level in that encoding, scan for the replacement character, rebuild a damaged file from an intact copy; never converts an encoding as a side effect |
| [`console-fill`](skills/console-fill/SKILL.md) | Release | design | Fill a web console from a versioned sheet: local pre-flight, owner gates for the plan, declarations, secrets and the final submit, resume when the item exists, look before claiming |
| [`staged-release`](skills/staged-release/SKILL.md) | Release | design | Ship a new version through a store's or registry's official API: validate, upload to a track, promote, staged rollout with a brake; production only on the owner's word |
| [`evaluate-harness`](skills/evaluate-harness/SKILL.md) | Self-improvement | design | Judge a change to the harness by data: a minimal trace per session, a composite score with named components (cost kept apart), a Pareto front per task kind, a verdict the owner approves - never auto-promote; never run |
| [`scope-census`](skills/scope-census/SKILL.md) | Governance | proven | Classify the entire collection (`method x <case> x mixed`) in parallel, with verification |
| [`abstraction-ladder`](skills/abstraction-ladder/SKILL.md) | Documentation | candidate | Clickable map of the ecosystem by audience depth: the manifest is the source of record, the HTML is disposable; diagram before prose; tree graph and catalog regenerated after every change |
| [`git-security`](skills/git-security/SKILL.md) | Hygiene | operating | Versioning hygiene and secrets protection (assume a hardcoded credential until proven otherwise) - deep guides in [`references/`](skills/git-security/references/README.md) |
| [`git-setup`](skills/git-setup/SKILL.md) | Hygiene | operating | Safe initial git setup for a repository |
| [`git-commit-push`](skills/git-commit-push/SKILL.md) | Hygiene | operating | Commit + push with the security checklist |
| [`git-push`](skills/git-push/SKILL.md) | Hygiene | operating | Push with the pre-flight security check |

### Agents

Agents hold judgment - the calls a fixed procedure cannot make - and point at the skill
that holds their procedure.

| Agent | Role | Maturity | Focus |
|---|---|---|---|
| [`legacy-analyst`](agents/legacy-analyst.md) | Phase 1 analyst | operating | Photographs the legacy with file:line and settles hypotheses one per turn in a fixed status vocabulary - never infers intent, suggests improvements or fixes code while validating |
| [`feedback-analyst`](agents/feedback-analyst.md) | Self-improvement | design | Reads the typed claims of the episodic logs (corrections, misses, wrong outputs, collisions), finds patterns per agent or skill and proposes exact edits; a human approves |
| [`env-setup`](agents/env-setup.md) | Workspace setup | candidate | Sets up or repairs a person's AI workspace by profile: detects first, runs only what is missing, shows network commands before running, journals every machine change so it can be undone, ends with one real question the base must answer |
| [`domain-oracle`](agents/domain-oracle.md) | Before plans and decisions | candidate | Answers a rule-heavy domain read-only: the rule id, the source, the validity, the state on each system, the proving vector, the dated facts ahead; proposes the catalog entry on a gap; never decides |
| [`ecosystem-curator`](agents/ecosystem-curator.md) | Ecosystem map | candidate | Keeps the abstraction-ladder map current: chooses mode A (generator) or mode B (extend an approved page), edits the spec never the HTML, verifies parity before claiming it |
| [`docs-writer`](agents/docs-writer.md) | Documentation | operating | The single writer of code-derived docs: template by unit type, required sections validated, one table per data document, provenance on every document, links only to markdown, never speculates; tester handoffs |
| [`build-analyst`](agents/build-analyst.md) | Build audit | candidate | Runs a registered build, audits every risky warning as a finding with file:line and a real fix (never a suppression), verdict CLEAN / SUFFICIENT / BROKEN, report archived with the work item |
| [`build-cleaner`](agents/build-cleaner.md) | Build | candidate | Runs the registered build for any session, so nobody asks a person to compile, and zeroes the project's own warnings and hints by class under one rule - behaviour untouched, else reported as needing a decision; never a suppression, never a commit |
| [`settings-mapper`](agents/settings-mapper.md) | Ecosystem build | operating | Finds and registers every setting that changes an execution path, before any pipeline is mapped: kinds incl. frozen code flags, reachability per build profile, areas and cross-area, patterns as the case's table; only writer of the settings registry |
| [`pipeline-builder`](agents/pipeline-builder.md) | Ecosystem build | operating | Maps one path per area and condition and satisfies the pipeline gate: asks which settings are active, reads the merged layer and checks graph freshness, collisions, client deltas, override parity (candidate), shared-state analysis |
| [`version-diff`](agents/version-diff.md) | Cross-version check | candidate | Compares a unit and its pipelines across the active maintained lines from each line's documents, never code; coverage first, a missing document stops it; DIFF with port candidates the owner decides |
| [`folder-importer`](agents/folder-importer.md) | Legacy intake | candidate | A person's local folders of past work items into the base's ticket folders, one at a time: backup gate, first folder supervised, dedup, curate (no secrets), only that folder versioned, commit and deletion prepared, deletion only after it landed |
| [`workspace-cleaner`](agents/workspace-cleaner.md) | Workspace hygiene | candidate | One folder per project, in step with its server: finds worktrees, second clones and copies left behind, proves each one whole on the remote before it leaves, reports what lives only on this machine; check mode by default, removal only with the owner's quoted word |

### Runtime tools

Standard-library Python (and a few PowerShell scripts), each group with its own README,
example configuration and tests. The full list with commands is in
[runtime/README.md](runtime/README.md).

| Group | What it does |
|---|---|
| [`kit_lint.py`](runtime/kit_lint.py), [`coverage.py`](runtime/coverage.py), [`levels.py`](runtime/levels.py) | Guard the kit itself: versions, leaks against each case's deny-list, links, scope lines, sizes, technique coverage, adoption levels |
| [`registry/`](runtime/registry/README.md) | Decision registers and their index, the project inventory, generated ledgers |
| [`migration/`](runtime/migration/README.md) | Move an old store into the base by manifest, with a dry run, an update mode and a retirement gate |
| [`close/`](runtime/close/README.md) | The closing script that ends the retention chain |
| [`testing/`](runtime/testing/README.md), [`browser/`](runtime/browser/README.md), [`build/`](runtime/build/README.md) | Suite runs with a baseline diff, a headless browser runner, registered builds with a warnings audit |
| [`portfolio/`](runtime/portfolio/README.md) | The work-tree checker, the day queue, the panel and the decision views, the project board and the three queues |
| [`events/`](runtime/events/README.md) | The event log of a case: one JSON line per fact, appended by the tool that measured it (design; the queues, the tree comparison, the close script, the suite run, the build, the browser run, the guards and the memory index write it, and a session records four facts of the conversation), the tracer that adds a closed session's lines up into one trace, and the evaluator that scores the traces and proposes a verdict |
| [`publish/`](runtime/publish/README.md) | A prepare-only publish plan across several repositories |
| [`guards/`](runtime/guards/README.md), [`adapters/`](runtime/adapters/README.md) | Encoding and revert guards behind the plugin hooks; per-tool agent stubs and MCP activation |
| [`graph/`](runtime/graph/README.md), [`ladder/`](runtime/ladder/README.md), [`memory_index.py`](runtime/memory_index.py) | Code graphs, the clickable map of an ecosystem, a rebuildable index of the episodic memory |
| [`sources/`](runtime/sources/README.md), [`data-probe/`](runtime/data-probe/README.md), [`weekly/`](runtime/weekly/README.md), [`install-journal/`](runtime/install-journal/README.md) | Archives of official sources, read-only database probes, a weekly evidence report, machine changes recorded with their inverse |

### Templates and docs

The templates a case copies and fills in are in [`templates/`](templates/) and listed in
[runtime/README.md](runtime/README.md). The documents:

| File | Role |
|---|---|
| [`INSTALLATION.md`](INSTALLATION.md) | Executable installation: choose track, team profile and level first; Day 1 for both tracks; Day 2+ per track (legacy: size -> pilot -> first cycle; greenfield: frame -> Round 0 -> first front); moving up; what to never do |
| [`docs/ADOPTION-LEVELS.md`](docs/ADOPTION-LEVELS.md) | The three adoption levels: every piece placed once (core or situational), triggers to move up, how a case turns a level on today, what the plugin format can enforce (measured) |
| [`profiles/legacy.md`](profiles/legacy.md), [`profiles/greenfield.md`](profiles/greenfield.md) | The two tracks: Day 1, entry, success criterion, the track's candidates |
| [`profiles/solo.md`](profiles/solo.md), [`profiles/team.md`](profiles/team.md) | Where derived artifacts live and who builds them ([EK#5](DECISIONS.md)) |
| [`AGENTS.md`](AGENTS.md) | Rules for whoever (person or agent) edits the kit |
| [`docs/KNOWLEDGE-BASE-STRUCTURE.md`](docs/KNOWLEDGE-BASE-STRUCTURE.md) | Phase 0 - the vessel's layout: `AGENTS.md` + thin adapters, projects and areas, registers, what each file is and which tool checks it |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | The three layers (method / runtime / case) and how material flows between them |
| [`docs/MATURITY.md`](docs/MATURITY.md) | The maturity labels and how a technique moves up |
| [`docs/TECHNIQUES.md`](docs/TECHNIQUES.md) | **The technique register and its coverage**: every technique the method knows (T01-T146), where it lives in the kit or which wave brings it, and how much of the register the kit already holds. Source of record: [`docs/techniques.csv`](docs/techniques.csv); `kit_lint.py` keeps it honest |
| [`docs/AUTHORING.md`](docs/AUTHORING.md) | How to write a skill or an agent: which one (judgment / fixed procedure / what a script can check), required sections, the "Use when" description rule and its always-on token cost, references/ and templates/, maturity, size, links, no case content |
| [`docs/MIGRATION.md`](docs/MIGRATION.md) | Adoption-first migration: counterparts before retirement, by script with a dry run, never fix content, SUPERSEDED never deleted, the frozen-source retirement gate; the 0.7.0 consolidation as worked example |
| [`JOURNAL.md`](JOURNAL.md) | The product journal: one method insight per line, append-only, the one-session deadline, how a line graduates into a technique row |
| [`DECISIONS.md`](DECISIONS.md) | The kit's numbered decisions |
| [`CHANGELOG.md`](CHANGELOG.md) | Version history; its older entries are in [`CHANGELOG-ARCHIVE.md`](CHANGELOG-ARCHIVE.md) |
| [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md) | What the kit owes to others, and the tools it uses without shipping them |

## Repository layout

```text
engine-kit/
|-- .claude-plugin/   plugin.json + marketplace.json (installable from this repository)
|-- skills/           the method: fixed procedures, one folder each
|-- agents/           judgment personas
|-- templates/        starting files a case copies and fills in
|-- runtime/          the tools, one group per folder, each with tests
|-- hooks/            plugin hooks: the guards, opt-in per project, warn-only
|-- profiles/         the tracks (legacy, greenfield) and the team profiles (solo, team)
|-- docs/             adoption levels, architecture, structure, authoring, migration,
|                     maturity, techniques
|-- AGENTS.md         rules for whoever edits the kit
|-- INSTALLATION.md   choose track, profile and level; Day 1; the days after
|-- DECISIONS.md      the kit's own numbered decisions (EK#N)
|-- CHANGELOG.md      every version (older entries: CHANGELOG-ARCHIVE.md)
`-- JOURNAL.md        the product journal: one method insight per line
```

Your company's content - the case - never enters this repository
([docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)).

## Project status

**0.9.0**, before 1.0. The technique register ([docs/TECHNIQUES.md](docs/TECHNIQUES.md))
lists 164 techniques: 163 are in the kit, one is partial. That one is the **portability
proof**: a whole cycle run with the kit alone on a project unrelated to the cases it came
from. Version 1.0 is reserved for the release that passes it
([DECISIONS.md](DECISIONS.md), EK#8). Progress is measured by the register, not claimed.

## Contributing

- Open an issue for a bug, a gap or a question about the method.
- A method lesson from your own use is welcome as an issue or a pull request that adds one
  line to [JOURNAL.md](JOURNAL.md): how to work, never your client's content.
- Before a pull request, read [AGENTS.md](AGENTS.md) and run the kit's own guard:

  ```text
  python runtime/kit_lint.py --require-denylist --denylist <your-deny-list.txt>
  ```

  It must end with 0 errors. Your deny-list stays on your machine.

## Professional services

The kit is free and stays free. Help to adopt it - installation in your company, training
of your team, and follow-up of the first cycles until they run on their own - is offered by
the maintainer as a paid service. Open an issue or reach the maintainer through their
GitHub profile.

## License

Licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE) and
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

The kit adapts techniques from [harness-kit](https://github.com/romabeckman/harness-kit)
(MIT) and one idea from [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) (MIT);
each place that uses one says so. The license grants no right to use the names
"Engine Kit" or "engine-kit" for a derived product or service.
