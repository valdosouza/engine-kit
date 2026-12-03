# Changelog

**Scope**: method

Newest first. Every entry: what changed, why, and where the evidence came from
(described, never imported — see [docs/MATURITY.md](docs/MATURITY.md)).

## [Unreleased]

Nothing yet.

## [0.9.0] - 2026-12-03 - what a real adopter gave back

One step of the best-of-both round between the kit and case two's base, released on its
own ([EK#39](DECISIONS.md)): what case two ran since it adopted the kit comes back as three
label changes and eighteen new techniques. The kit holds 35 skills, 13 agents, 17 runtime
tool groups and 28 templates, unchanged; the register lists 164 techniques, 163 in the kit
and one partial (T100, the portability proof). A case on 0.8.0 reads the two lists at the
end of the entry below: neither asks it to change anything.

- **What a real adopter gave back (2026-12-03): three labels move, eighteen techniques
  join (T147-T164)**. Case two (a multi-developer product team on a compiled legacy product
  kept in SVN) compared all 146 rows of the register with its own base and handed the kit
  what it had run since. Read in that case's material, described here, never imported.
  The register lists 164 techniques: 163 in the kit, one partial (T100).
  - **Labels** ([MATURITY.md](docs/MATURITY.md), no silent upgrade):
    - **T103 bounded agent loop and T104 defensive parsing: `design` -> `candidate`**. First
      real run: the test-suite commit watcher (T75) of case two drives one agent per new
      revision with a timeout per call, an attempt cap (three incomplete attempts park the
      revision `blocked`; only a person's retry runs one more; covered by its tests), the
      end states completed, retry and blocked, and a report file accepted only when every
      required section is there - never a default. Still unrun, and said so on
      [agent-runs.md](skills/front-protocol/references/agent-runs.md): the total and
      per-phase caps, the rework cap, `failed`, and the fenced-block and brace extraction.
      `candidate`, not core: an unattended loop fits some projects only.
    - **T60 honesty audit: `operating` -> `proven`**. Second case: a maturity line on all of
      case two's 70 skills and agents, checked by its close script.
    - **Kept**: T52 (already `proven`); T53 (the second case runs "never the value" inside a
      diff gate, not the report with risk and plan); T98 (two of the lint's six checks);
      T74 (the kit's install journal was distilled from case two's suite installer, so
      seven more of its setup scripts using it are the same case, not a second one); T16
      (a template field, not yet run on a process); T140 (a session commits only its own
      files, but no declared owner and no refusal of another session's request).
  - **New rows, each where its procedure already lives** (`candidate` unless marked
    `operating`, core):
    - [change-gate, version and design](skills/change-gate/references/version-and-design.md):
      **T147** version stack gate; **T152** legacy design minimum.
    - [assess-legacy-repo, evidence and sources](skills/assess-legacy-repo/references/evidence-and-sources.md):
      **T153** close open items by evidence; **T154** an AI answer is a pointer, not
      evidence (`operating`, also a bullet in hypothesis-validation section 5); **T155**
      source-driven harvest with labels per version; **T156** mechanism discovery by
      self-registration and fan-in.
    - [close-and-retain, state and closure](skills/close-and-retain/references/state-and-closure.md):
      **T150** workflow state per change and a blocking close; **T160** promote work-item
      knowledge (`operating`, also step 7 of the retention chain in the skill); **T161**
      session closure lifecycle, with the commit kept prepare-only.
    - [memory-engineering, stale and quality](skills/memory-engineering/references/stale-and-quality.md):
      **T158** two-level stale check; **T159** knowledge-quality scorecard.
    - [decision-rounds, owner companion](skills/decision-rounds/references/owner-companion.md):
      **T162** owner companion over ordered open items.
    - [test-gate, evidence integrity](skills/test-gate/references/evidence-integrity.md)
      section 8 and [AUTHORING](docs/AUTHORING.md) section 10: **T148** zero checked is not
      a pass (`operating`); **T151** machine-path indirection (`operating`, AUTHORING).
    - [guards README](runtime/guards/README.md): **T149** minimal-diff hygiene gate - the
      rule only; the kit ships no gate script for it yet.
    - [pipeline-builder](agents/pipeline-builder.md), rule 9: **T157** rebuildable process
      documentation (`operating`).
    - [AUTHORING](docs/AUTHORING.md) section 4 and the
      [agent template](templates/AGENT.template.md): **T163** explicit agent decision
      table - recommended, not required: no check, and the 13 agents gain it when next
      edited.
    - [review-pack, technical half](skills/review-pack/references/technical-half.md),
      Estimate: **T164** estimate confidence uplift.
  - **Folded, no row**: evidence binaries are not knowledge - a bullet of the deliverable
    gate, and T92's rule says it. **Not taken as a row**: "no update-and-retry after a
    failed agent commit" - in the kit agents never commit (T29); one paragraph in
    [prepare-only](skills/change-gate/references/prepare-only.md) section 1 for a case
    that lets them.
  - **Journal**: 22 lines, one per insight, each naming where it landed.
  - **Adopters: re-check**: none - no gate sentence, adoption line, file location or
    release word of `AGENTS.md` changed.
  - **Case files to reshape**: none required. A case that adopts T150 adds a state file per
    change; one that adopts T158 adds `read_at` to new code-citing documents.

## [0.8.0] - 2026-12-01 - convergence, open source, the event log

Everything the kit gained since the 0.7.0 consolidation, released under one number
([EK#38](DECISIONS.md)); 1.0 stays reserved for the portability proof (EK#8). In the order
it happened: the four waves that brought the register's techniques into the kit and the
stages of the exit tests (2026-10-21 to 2026-10-28, in
[CHANGELOG-ARCHIVE.md](CHANGELOG-ARCHIVE.md)); the convergence that recorded every known
technique, the portfolio governance module and the publication as open source under the
Apache License 2.0 (2026-11-15); the parity read against case zero's base (2026-11-30);
and the event log with the tracer and the evaluator that read it (2026-12-01, `design`).
The kit holds 35 skills, 13 agents, 17 runtime tool groups and 28 templates; the register
lists 146 techniques, 145 in the kit and one partial (T100, the portability proof).

A case that moves here from 0.7.0, or from a commit in between, reads the **Adopters:
re-check** and **Case files to reshape** lists of the entries below and of the archived
ones ([INSTALLATION.md](INSTALLATION.md#moving-to-a-newer-kit-version)).

- **Hygiene read of the event-log entry (2026-12-01)**. The text the entry below brought
  (57 files, about 4,450 added lines: the design, the READMEs, the code's comments and
  messages, the tests' data) was read whole for what identifies a case beyond the
  deny-list's words. Nothing was found: no name, path, address, machine or domain rule,
  no sentence in another language, no number taken from a case - the examples are the
  kit's fictional ones (`acme-api`, `ORD.E2.P3`, line `2.1`, the worked example of the
  front). What the read did find was the kit's own: a passage of
  `event-log.md` written twice, a proposal there that had since been built, and three
  sentences of the entry below that later items of the same entry had overtaken - all
  corrected. The read was done by the assistant at the owner's request: the person's
  read that `AGENTS.md` asks for before a release is still the owner's, and the lint ran
  with one case's deny-list.
- **The event log (2026-12-01, T146, `design`)**. The kit measured much and learned
  nothing from it by itself: the records a trace per session is "built from" are prose.
  New technique, in module M8 beside `evaluate-harness`: the tool that measured a fact
  appends one JSON line when it happens - counts and pointers, never content.
  - **New runtime group `runtime/events/`**: `events.py` (`emit`, `check`, `types`; as a
    module `emit()` and `try_emit()`, which never fails its caller), 13 tests. It refuses
    an unknown type, a text over 80 characters and a file inside the kit.
  - **The trees write it**: new `runtime/portfolio/tree_events.py`. Every measure taken
    with `--events` (`check_tree.py`, the board, a queue) is compared with the one
    before, kept in `tree-state.json` beside the log, and the difference is recorded:
    `step.rung_changed`, `step.done` (estimate against real days), `impediment.opened`,
    `impediment.resolved`, `finding.recorded`, `change_request.opened`. The first measure
    only writes the state; a line is recognised by item, type, date and order, never by
    its text; two measures at once are kept apart by a lock file.
  - **The three queues write it** with the new shared option `--events <file>`: nine
    types for the acts of a session, from `step.started` to `impediment.released`.
    `--start` mints the session's id and keeps it in the lock, and a fact read off the
    trees takes the session that holds the lock on that work. 17 new tests in
    `runtime/portfolio` (157 in the folder).
  - **The design**: `skills/evaluate-harness/references/event-log.md` - the rules, the
    line, what each tool records, the four lines a session records, the questions it
    answers, the order of building and the points left open for the owner.
  - **The closing, the suite and the build write it**: `close.py` appends `session.closed`
    (each check's status, the findings; `--outcome`, `--kind` and `--session` only when
    the caller gives them; never on a dry run); `suite.py run` appends `suite.ran` (the
    counts, the seconds, the commit - never a test's name); `build.ps1 -Events` appends
    `build.ran` through the Python writer, so a machine without Python records none and
    says so. New configuration key `events` in `close.json` and `testing.json`; new
    `--text` in `events.py emit` (a value never read as a number). 7 + 3 + 1 new tests,
    12 new checks in the build's PowerShell tests.
  - **A session records four facts of the conversation**: `card.read` (the independent
    reading), `go.given`, `gate.scored` (one line per pass, the failed ones too) and
    `decision.answered` (one per question). `change-gate` (step 4 and the execution
    card, sections 1.6 and 1.7), `delivery-gates` (the gate record) and
    `decision-rounds` (after every round) carry the step, for a case that keeps a log;
    the values are read from the record just written, ids and counts only. Nothing
    checks a number a session types, so the writer checks what it can: in these four
    types a data name outside the list, a value of another kind, `go.given` without
    `mode` or `gate.scored` without `gate` is refused. `events.py types <type>` prints
    the list, and a test holds the design's table to the code. Given the log, a queue's
    `--start` prints the session's id, for `--session`. 9 new tests (22 in
    `runtime/events`).
  - **The tracer reads it** (T59): new `runtime/events/trace.py` appends one line of
    `traces.jsonl` per session that has a `session.closed` line - the fields of the
    trace design that a line carries, each copied or added up, never interpreted. A
    field no line carries is left out and named: the tokens always, `variant` unless
    `--variant` says it, `corrections` until the memory index writes its lines (below). A line with no session id joins a session
    only when exactly one can take it (same project, days that hold it); a closing
    with none is a session of its own; the run counts what stayed out. A second run
    writes nothing; `--redo` supersedes. 20 new tests (42 in `runtime/events`), one in
    `runtime/close` that reads a real closing into a trace. The trace design gains a
    section saying which field comes from which line.
  - **The evaluator scores the traces** (T59): new `runtime/events/score.py` prints, by
    the design's formulas, the components G, R, H, D, E, the quality Q and the cost C of
    each trace; per task kind and variant the sessions, medians and spreads; and each
    candidate read against the baseline's noise band, with the verdict the rule
    proposes (promote, reject, trade-off, no evidence). It writes nothing and decides
    nothing. The weights, the minimum of sessions, the baseline's name and the cost
    unit come from the owner's `score.json` beside the traces (`score.example.json`),
    and every report prints them with the decision's id. Where the design was silent
    the code had to choose - what "both have" means, one unit of cost, a candidate
    over several task kinds - and the trace design lists each choice as a proposal. 22
    new tests (64 in `runtime/events`): the design's example trace scores 0.66 and its
    worked example gives the four verdicts it describes.
  - **The last three writers**: every type the writer knows now has its tool.
    `runtime/browser/run.mjs --events` appends `browser.verified` (the verdict counts
    and the seconds) for a run that reached its cases. The guards' `hook.ps1`, with a
    new `events` section in `guards.json` (`file`, `project`; shipped off in the
    template), appends `guard.fired` for each guard that answered - which guard, at an
    edit or a commit, how many findings, whether the harness asked; `codepage.py
    --events` appends it for a scan that finds damage and for a refusal, and
    `encoding.repaired` for a repair. `memory_index.py build --events` appends
    `claim.recorded` for each claim of an episodic log that the build before had not
    seen (its type, agent, status and confidence - never its text), by a state file
    beside the log; the close script passes it its log and its session. The tracer now
    reads a session's `corrections` from those lines, so H has a source. The Node runner
    and the PowerShell hook write through the Python writer, like the build. New tests:
    10 for the claims, 5 for `codepage.py`, 2 for the hook, 4 for the browser runner
    (new `runtime/browser/tests`, with a stand-in for Playwright that opens no
    browser), 1 in `runtime/close`; 74 in `runtime/events`.
  - **Honest labels**: built and tested, never kept by a case, hence `design` - for the
    log, the tracer and the evaluator alike. The browser line has not been written by
    a real browser run (Playwright is not on the machine the tests ran on).
  - Register: 146 techniques, 145 in the kit; 17 runtime groups. `evaluate-harness`,
    `portfolio-governance` and the READMEs point to it.
  - **Case files to reshape**: none. A case that wants the log passes `--events` when it
    generates its queue pages; a lock written before this version has no session id, and
    its lines are recorded without one. Its `guards.json` may take the new, optional
    `events` section (`templates/guards.example.json`).
- **The changelog's older entries move to an archive (2026-11-30)**. This file had reached
  the lint's 60 KB budget. The entries written from 2026-10-21 to 2026-10-28 and the
  releases before 0.7.0 are now in [CHANGELOG-ARCHIVE.md](CHANGELOG-ARCHIVE.md), without a
  change of wording; this file keeps the entries since 2026-11-15 and the 0.7.0 release,
  which the lint's version check reads. `AGENTS.md` and the README say where the older
  entries are.
- **Ten-word comparison against BMAD-METHOD (2026-11-30)**. Run at commit
  `e435a225`: no prose copied, the code matches are boilerplate (`THIRD-PARTY-NOTICES.md`).
- **Hygiene read of the parity entry (2026-11-30)**. The text the parity entry below
  brought (39 files, about 4,600 added lines) was read whole for what identifies a case
  beyond the deny-list's words. No name, path, address or domain rule was found. Reworded:
  in `agents/build-cleaner.md`, the description of the case and five terms of the
  workflow and the fix table that named one toolchain's own vocabulary; in `skills/encoding-safe-edit`, one
  trigger phrase and one anti-pattern, for the same reason; in `rhythm.md` (T145) a
  phrase that pointed at the case's domain; in `front-close.md` a count that did not match
  its list; in the entry below, one word about what the case publishes. Kept, as evidence
  that identifies nobody: the measurements of section 1.9 of batch execution and of the
  independent reading. The read was done by the assistant at the owner's request: the
  person's read that `AGENTS.md` asks for before a release is still the owner's, and so is
  the ten-word comparison against BMAD-METHOD.
- **Parity with case zero's base (2026-11-30)**. The first parity read between the kit and
  the base it was distilled from, two weeks after the convergence of 2026-11-15. Everything
  that base had learned since entered the kit as method; an independent audit of the 72
  items of the earlier inventory found 62 in the kit, 9 partial and 1 absent, and three of
  the partial ones are closed here. The register goes from 132 to 145 techniques (144 in
  the kit, T100 still partial); 35 skills, 13 agents.
  - **New runtime tools** (`runtime/portfolio/`, all `candidate`):
    - `board.py` (T133), the project board: product, project, subject, open step, three
      bars per level, a button that copies the prompt to answer the decisions;
    - `exec_queue.py` (T134), `decision_queue.py` (T135) and `dependency_queue.py` (T136):
      three queues in one precedence order, each row with the prompt that opens its
      session; `--start` checks the step's stamp and takes an exclusively created lock,
      `--check` runs after every finding, `--release` when the session closes;
    - `queue_common.py`: the order, the stamp, the locks and the page they share;
    - `check_tree.py`: the impediment without an address (T137), `--session-words`,
      `no_address` in the JSON;
    - `panel.py`: three levels, `--pages` (the board and the queues with their doors) and
      `--back-link` (T143).
    - Tests: 140 in the folder (79 checker, 26 panel, 35 new).
  - **New agents**: `build-cleaner` (T141) and `workspace-cleaner` (T142), both `candidate`.
  - **New skill**: `encoding-safe-edit` (T144, `candidate`) with
    `runtime/guards/codepage.py` (detect, scan, byte-level replace, repair from an intact
    copy; 11 tests). The protocol ran in one case with inline commands; the script is the
    kit's own form of them and has not run in a case yet.
  - **In existing pieces**:
    - `change-gate` references/batch-execution.md: the independent reader before the yes
      (T138, section 1.6) and related tests per change with the whole suite once per step
      (T139, section 1.9); sections 1.6 and 1.7 became 1.7 and 1.8;
    - `portfolio-governance`: the board and the queues (section 6), the impediment with an
      address (section 5), one owner session per file (T140, section 7), a new reference
      `front-close.md` with the single closing checklist, the sessions opened from a page
      and the subject tracker from a phone (T145, **design**, never run) in `rhythm.md`;
    - `test-gate`: the suite once per step; `decision-rounds`: a question to the owner
      stands alone, one per message (the journal line of 2026-11-01, open until now);
    - `abstraction-ladder` and `runtime/ladder/generator.py`: a pack with a single tier
      shows that tier's flowchart on its entry page; the map as the single entrance of the
      base;
    - `front-protocol` references/worktrees.md: the end of a worktree;
    - `INSTALLATION.md`: the parity read (step L6, item 3) and the origin line of a copied
      piece.
  - **Third-party notice**: BMAD-METHOD (MIT) for the idea behind T138, in
    `THIRD-PARTY-NOTICES.md`, `NOTICE` and the README. The kit's text was written from the
    case's own adaptation; the ten-word comparison against that project **was not run** and
    is owed before the release that ships it.
  - **Left out, on purpose**: the case's own agents for its domain, its stack and its
    release channels (case content); a tracking agent per subject (kept as the design note T145: an
    agent adds always-on cost, [EK#15](DECISIONS.md)); a parity tool (the read is a
    procedure in `INSTALLATION.md` for now). Still open from the audit: the migration does
    not warn when `scope_line` is unset; the portability proof (T100) has no written
    procedure; the outside kit's domain modelling and memory conventions were not adopted.
  - **Not verified**: the four new pages were generated and their structure tested, but
    not opened in a browser by whoever wrote them.
  - **Adopters: re-check**: the Prepare-only paragraph of `AGENTS.md` gained "every file
    has one owner session, and only that session commits it".
  - **Case files to reshape**: an open impediment that another session resolves cites
    `<project>:<ITEM>` in its "Resolves"; a `suite` proof records the commit, the count
    and the time; an execution card's Order of changes names the related tests per change
    and the whole suite as its last change, and its State gains the "Independent reading"
    line; a case that wants tabs in the dependency queue adds `_dependency-tabs.md` to its
    data folder; a copy of a kit piece gains its `**Origin**` line.

- **Open source under the Apache License 2.0 (2026-11-15, EK#37)**. The kit gets its own
  public repository; the paid part is the service around it.
  - Added `LICENSE` (the official Apache-2.0 text), `NOTICE` (copyright, the adapted
    harness-kit techniques, and the names not licensed), and `"license": "Apache-2.0"` in
    `plugin.json`.
  - EK#37 revises EK#1 and EK#32: the kit's home is its own repository, so `INSTALLATION.md`
    and `docs/ARCHITECTURE.md` now point there.
  - `README.md` is rewritten for a first-time reader at a software house. It covers why the
    kit exists, who it is for, what you get, how the loop works, the principles, a quick
    start, adopting in levels, what is inside, the status, contributing, professional
    services and the license.
  - `runtime/publish/publish_plan.py`: publishing the base branch itself no longer prepares
    a pull request from the branch into itself (27 tests).

- **Third-party notices (2026-11-15)**. A licence check before the first publication.
  `THIRD-PARTY-NOTICES.md` lists what the kit owes to others:
  - harness-kit (MIT): techniques adapted in the kit's own words, credited where they are
    used. A shared-ten-word comparison of every kit file against harness-kit 1.3.2 found no
    copied text or code. Its licence is kept as a courtesy.
  - the tools the adopter installs (Playwright, the graph tool, git, svn, the GitHub CLI);
  - the exit-test project that was not shipped.

  `AGENTS.md` now requires a notice row before the commit that brings a third-party piece.
  The kit itself still has no licence of its own: that is the owner's decision.

- **A legacy process that crosses areas gets its own folder (2026-11-15, EK#36)**. A
  process inside one area keeps its analysis at the area root, as before. A process that
  crosses areas lives in `<project>/PROCESSES/<process>/`, with its document, inventory,
  reading batches and `HYPOTHESES.md` together; the areas it touches point to it.
  `ledger_gen.py` lists every document there: kinds map keys `process_folder` (default
  `PROCESSES`; empty turns it off) and `process_default`, and `--changed` watches the folder.
  The rule is in `assess-legacy-repo` (Output) and in the `AGENTS` template's placement
  table. Registry tests: 25.
  - **Adopters: re-check**: the placement table of `AGENTS.md` gains the two rows for a
    legacy process.

- **Every open JOURNAL line has landed (2026-11-15)**. The 55 lines that strengthen
  existing rows are now in the kit (one was already covered), and the JOURNAL names where
  each one lives. In brief:
  - **Migration and intake**:
    - `migrate.py` gains a per-line `root` column (several source roots in one manifest)
      and `--update` (refresh an existing target, with a before/after diff file);
    - the example config gains a `plain-doc` kind for files without extension;
    - `retire_gate.py snapshot --manifest-only` and `retirement.include` limit the snapshot
      to the manifest;
    - `validate-registry.ps1` reads `caseValues` from `.engine-kit/close.json` when the flag
      is absent;
    - `docs/MIGRATION.md` gains the fixed steps of every intake round: areas first, source
      checked against its remote, secret sweep, live and closed prompts apart, project gate
      rerun, decide the place before moving, a mixed document's owner decided by measure;
      plus re-entry before retiring a remote repository.
    - Tests: migration 46, close 71.
  - **Vessel and hygiene**:
    - placement rules for several apps in one repository, shared knowledge with one owner
      and documents living in a code repository;
    - the code folder names the project; a technical context file per stack; an index that
      groups images by folder;
    - the base's own commit waits for the release word;
    - a naming rule between kits and a provenance register;
    - picking a scope value the case does not already use;
    - a human hygiene read before every release;
    - the legacy code-page limit of the encoding guard;
    - the git pack is now prepare-only with a quoted release;
    - the format-assumption inventory and the process reading of a legacy.
  - **Gates and fronts**:
    - a plan's risks list each writing action's repetition, origin and interrupted write,
      and its keys are read against its behaviour sentences;
    - tenant isolation proved end to end;
    - REFACTOR as its own test-gate step, and the rework log as failing tests (harness-kit,
      MIT);
    - whole candidate versions and the three worst sessions in evaluate-harness;
    - the session brief, the owner's precedence sheet, the coordination resume plan;
    - outside-authority consultations prepared for the owner to send, and a periodic
      regulatory watch.
  - **Open**: "one folder per process" (JOURNAL line of the process skeleton) conflicts
    with the rule that a legacy analysis sits at the area root; it waits for a decision.
  - **Adopters: re-check**: the `AGENTS.md` Placement bullets and decision-table row, and
    the Governance sentence on the base's own commit; a plan's Risks now carry the write
    and key readings; a Test plan names REFACTOR as its own step.
  - **Case files to reshape**: an area `INDEX.md` gains a Documents section (one line per
    document, the rest grouped by folder).

- **The 19 planned techniques land (2026-11-15)**. The register has no `planned` row left:
  131 rows in the kit and 1 partial (T100, the portability proof).
  - **New skills**:
    - `dev-servers` (T112, candidate);
    - `console-fill` (T113, **design**: its sheet, pre-flight and route map were built in
      case zero, but the walk through the console had not run);
    - `staged-release` (T114, **design**: the signed build and the credential check ran,
      but no upload, promotion or rollout had).
  - **New agent**: `domain-oracle` (T115, candidate), a read-only oracle for a rule-heavy
    domain.
  - **New runtime group**: `runtime/publish/` (T97, candidate), the multi-repository
    publish plan. It is prepare-only by construction and never runs a state-changing
    command; it has 26 tests and is linked from `change-gate` prepare-only.
  - **In existing pieces**:
    - `change-gate` references/batch-execution.md: the execution card (T111), the blocked
      step with the cascade skip (T105) and the draft DDL beside the prompt (T131);
    - `decision-rounds`: the shared register for sibling products (T130);
    - `delivery-gates`: the visual identity as code, with a contrast probe (T132);
    - the `AGENTS` template: source or "not found" (T109), the base is the record (T110),
      and pieces born inside the base through junctions (T108, also in `kb-setup`); T110
      also in `retain-knowledge`.
  - **Design, never run**, credited to the outside harness-kit (MIT) where it comes from:
    - `front-protocol` references/agent-runs.md: the bounded agent loop (T103), defensive
      parsing of agent output (T104), mid-run steering (T107), state written before each
      call, a token ledger, a context pack per phase and a fixed role map;
    - `docs/AUTHORING.md` section 9: dual-mode skills (T106);
    - `docs/ARCHITECTURE.md`: the multi-tool runner (T101) and the central memory service
      (T102).

    The outside kit's uninterrupted autonomy and its automatic deploy are left out: the
    owner's stops win, and irreversible acts stay prepare-only.
  - **Maturity corrected**: `portfolio-governance` and the M10 rows are `candidate`, not
    `operating` - optional pieces with one case.
  - **Adopters: re-check**: the `AGENTS.md` core rules gained "source or not found", "the
    base is the record" and "pieces are born inside the base".

- **The portfolio panel (2026-11-15, T122, T123)**. `runtime/portfolio/panel.py` and
  `decision_view.py` port case zero's panel generator and decision view, in English, on top
  of the tree checker (imported, not copied). From the trees, the plan usage, the open
  sessions, the sprint file and the sprint-turn measure they write:
  - the day queue: blockers, release words, human proofs, round questions by days unlocked,
    alerts, then sessions outside the rules;
  - a self-contained HTML panel;
  - the per-project decision views;
  - the sprint-turn measure, which the next sprint's close reads back.

  Left behind as case tooling: publishing the page to a hosted address, the case's own
  decision-queue file, its session-folder conventions, and recognising the owner by name.
  Now generic: the owner's words are `--owner`, and a session belongs to the project whose
  folder it runs in. It now counts unlocked days through stage and subject dependencies too,
  and lists done steps with a pending proof as human proofs. The fictional example gained
  usage, sessions, sprint and measure files, and the tests grew to 105. The HTML was not
  checked in a browser. T123 moves to `in-kit`: all of M10 is now in the kit.

- **New runtime group `runtime/portfolio/` - the tree checker (2026-11-15, T117, T124)**.
  It is a port of case zero's checker with the same behaviour, now in English and reading
  the format of the `portfolio-governance` skill. It is one standard-library script that runs
  under `python -I`, with a fictional example portfolio (three projects, milestones, a notes
  file) and 79 tests. Left behind as case-specific: the lookup of a question's position in
  the case's own decision queue, and the case's dependency-map file. Generalised: the date
  from which "code before the process" is accused is now the earliest `photo` line, not a
  fixed date. The skill's 50% ceiling on local findings had been described as a panel
  alert; no tool computes it, and the skill and its reference now say so. T117 and T124 move
  to `in-kit`; T123 (the panel) stays `partial`. Level 3, with the skill.

- **New skill `portfolio-governance` (2026-11-15, M10)**, distilled from case zero's
  portfolio governance (one owner, two product lines, about ten projects, unattended
  coding). It brings:
  - the evidence-driven work tree and its six-rung ladder;
  - the sprint as the week of the token plan, with two currencies;
  - the decision stock with a traffic light, where a red milestone gets a decision round,
    not a batch;
  - one yes per batch, with trust earned per front;
  - the blocker as the only way back to the owner, and the finding containment test;
  - the generated day queue, panel and decision view;
  - the silent-project alert, one session per subject, the versioned baseline scope and
    the three-step intake.

  Two references (the work-tree format, the rhythm) and two templates come with it
  (`PORTFOLIO_PROJECT`, `MILESTONES`). Level 3, situational. Register: T116, T118 to T122
  and T125 to T129 move to `in-kit`. T117 (checker), T123 (panel) and T124 (silent-project
  alert) are `partial`: the skill holds their procedure, and the scripts are still to be
  written under `runtime/`. Maturity `operating`, one case.

- **The inventory is closed (2026-11-15)**. The parts of case zero's base not read before
  were read: the first stage of its portfolio governance, its governance prompts and session
  briefs, its live front prompts, its migration records and its process folders. This adds 27
  JOURNAL lines and T126 to T132: finding containment test, versioned baseline scope, trust
  earned per front and one session per subject (M10); a shared decision register for sibling
  products (M3); draft DDL beside the prompt (M4); visual identity as code (M5). The other 20
  lines strengthen existing rows and stay `open`. The lint now runs with case zero's
  deny-list (kept outside the kit) and ends with 0 errors.

- **The kit is a product for software houses (2026-11-15, EK#34, EK#35)**. The owner set
  the goal: an AI framework that the next software house adopts ready to use, with every case
  lesson consolidated and every case's content removed. EK#35 confirms EK#2: the kit is
  written in English, and each house fixes its own artifact language, as INSTALLATION step 3
  already asks. No file changed besides DECISIONS.md.

- **New module M10 Portfolio governance (2026-11-15, EK#33)**. It holds the case-zero method
  for governing many projects at once. `runtime/coverage.py` knows the module, and the
  register gains T116 to T125: the evidence-driven work tree, the tree checker, the token
  sprint, the decision stock, the batch yes, governance that never decides, the day queue,
  the generated panel, the silent-project alert and the three-step project intake. All of
  them are `planned`, `operating`, tier `candidate`. Their JOURNAL lines of 2026-11-15 now
  name their rows. No skill or runtime script exists yet.

- **Convergence wave 1: every known technique is now recorded (2026-11-15)**. The owner
  asked to gather everything the cases and the older kit copies had developed, so that no
  technique is lost for future projects. The raw material sits in `_intake/`, which is
  git-ignored and skipped by the lint. It was read against the register technique by
  technique; this entry only records:
  - **JOURNAL.md**: 59 new lines. They cover the open lessons of case zero's outbox
    (knowledge-base build), the plans of the older kit that never landed, techniques of an
    outside agent-orchestration kit (MIT; attribution goes with any piece that lands), and
    case zero's own practice, including its portfolio governance.
  - **docs/techniques.csv**: T97 to T115. Three of them register what the kit already runs
    (T98 kit lint and T99 adoption levels, `in-kit`; T100 portability proof, `partial`). The
    other sixteen are `planned`: case-zero practice as `operating`, ideas never run in a case
    as `design`.
  - The portfolio-governance lines wait for a decision on their module before they get
    rows. The lines that strengthen an existing row stay `open` until the text lands.
  - `runtime/kit_lint.py` skips `_intake`. No skill, agent or other runtime file changed.

Older entries - the ones written from 2026-10-21 to 2026-10-28, which this release also
carries, and the releases before 0.7.0 - are in
[CHANGELOG-ARCHIVE.md](CHANGELOG-ARCHIVE.md), unchanged.

## [0.7.0] - 2026-10-21 — consolidation

The kit existed as three divergent copies: the English plugin edition (this
repository's history, v0.3–v0.4), a Portuguese edition that kept evolving on its own
(v0.3–v0.6, outside version control) and a sibling runtime repository (v0.2–v0.3,
outside version control). Meanwhile both real cases kept improving the method for two
months without bringing anything back. Round 0 of the consolidation decided EK#1–EK#9
([DECISIONS.md](DECISIONS.md)).

- **One repository** (EK#1). History of the English edition imported with its commits;
  the Portuguese edition and the runtime folded in; every source file mapped in a
  consolidation manifest (kept by the kit's author, outside the kit: it names the source machines and cases since 2026-10-28).
- **Runtime inside the kit** (EK#3): `runtime/validate-registry.ps1`,
  `runtime/memory_index.py`, `runtime/build-memory-index.ps1`, `runtime/sync-skills.ps1`
  and `templates/` — ported from the old runtime and upgraded with the newer logic one
  case had evolved (cards and project dimension in the memory index, junction-based
  skill sync, stricter registry validation), neutralized and parameterized.
- **New `runtime/kit_lint.py`**: version agreement, leak check against case deny-lists
  kept outside the kit, links, Scope lines, skill size and maturity labels. The drift
  that produced three copies is now a lint error.
- **New skill `memory-engineering`** (from the Portuguese edition, translated): memory
  classes mapped to stores, episodic logs with claims, before/after-action loops,
  pipeline gate, consolidation cycle.
- **New `docs/ARCHITECTURE.md`** (from the Portuguese edition's unification proposal):
  the three layers, updated to the decided state.
- **Recovered `skills/git-security/references/SECRETS_PROTECTION_SETUP.md`**: linked
  since 0.3 but silently dropped by a broad `*secret*` ignore rule; the kit's own
  `.gitignore` now warns against such patterns.
- **Agent `feedback-analyst`** (from the old runtime) with maturity `design`.
- **Maturity labels** on every skill and agent (EK#7, [docs/MATURITY.md](docs/MATURITY.md));
  the kit's own [DECISIONS.md](DECISIONS.md); `.claude-plugin/marketplace.json` so the
  repository installs as a plugin marketplace; version history moved out of the README
  into this file.
- **Leaks removed**: case names, case descriptions and machine paths found in the three
  copies.
- **Known residue, scheduled for wave 1**: the git-security examples still follow one
  multi-repository layout (api / sync / legacy / docs / learning placeholders) and the
  installation guide covers the legacy track only.
