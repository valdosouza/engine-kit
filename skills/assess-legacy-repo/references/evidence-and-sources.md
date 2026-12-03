# Closing by evidence, legacy sources and shared mechanisms

**Scope**: method

Companion of the [`assess-legacy-repo`](../SKILL.md) skill and of
[hypothesis validation](hypothesis-validation.md). Four rules from case two (a
multi-developer product team): closing open items by evidence (T153), an AI answer as a
pointer (T154), the source-driven harvest (T155) and mechanism discovery (T156). T154 is
`operating` - every case that uses an assistant over its old documents needs it; the other
three are `candidate` ([labels](../../../docs/MATURITY.md)): they fit large legacy bases
with many open items and old sources.

## 1. Close open items by evidence (T153)

**The rule.** An open item that needs **no owner's choice** - a hypothesis, a gap, an
`unverified` claim - is closed by evidence, not by a round. It closes **only on a fact at
`file:line` that answers the whole item**; anything less narrows it.

- **Three entry forms, three weights.** A deterministic reading of the code (or a
  read-only probe) produces the fact that closes. People - developers and other users -
  and legacy documents only **narrow** an item or open a divergence; they never close it
  (T10).
- **Any repository the caller names is a valid source**, read-only, and is recorded in the
  project's registry in the same session: repository, branch, the commit or revision read.
- **Item by item**, in the order of the area's open items, with a short report after each:
  closed (with the fact), narrowed (what remains, as a smaller item), or not closable by
  evidence (why: it needs the owner's intent, the data, a run).
- **The owner can reopen** any item closed this way.
- **Never** answers a divergence or a business question, never commits, never changes an
  application repository.

**Why.** In the source case three hypotheses of one area were closed by reading, by hand,
with the same steps each time; the steps became the rule. Items that only needed a reading
were waiting in the owner's queue.

## 2. An AI answer is a pointer, not evidence (T154)

**The rule.** An answer from a chatbot or an assistant over old documents (a vendor's
help bot, an assistant over a wiki) is used **only to find the passage it cites**. The
claim comes from the passage, read in the source, with its own location. An answer that
cites nothing is not evidence of anything; it may suggest where to look.

**Why.** Such an answer reads like a summary of the sources and often blends several of
them, or several versions, into one sentence nobody wrote. Only the passage can be tested
against the code (section 5 of [hypothesis validation](hypothesis-validation.md#5-legacy-documents-t10)).

## 3. Source-driven harvest with labels per version (T155)

**The rule.** When a legacy source may say what a behaviour was meant to be (an old
tracker, change records, a wiki, release notes, a manual), harvest it **source first**:

1. **List the source before reading it**: one row in the project's legacy-documents
   register (name, kind, owner, how it is reached). A **fixed** source - a manual, a
   release note, a published specification - is copied with its hash and a text
   extraction made by a tool, one file per chapter with a marker per page. A **live**
   source - a tracker, a wiki, a knowledge base, a chatbot - stays listed, not copied;
   raw harvests live outside the knowledge base.
2. **Harvest deterministically**: repeatable read-only scripts with the topic's keyword
   rules in a file, so a second run gives the same rows.
3. **Atomic statements, labelled per version**: each legacy statement is one row, tested
   on the code of **each version named**, one label column per version
   (`confirmed-by-code` with `file:line`, `contradicted`, `not found`). A difference
   between versions is written as a version difference, apart from a divergence.
4. **A code-versus-document conflict** becomes a divergence entry with the revision and
   work item that changed the code; a person resolves it.

The item-driven closing (section 1) and the source-driven harvest meet: the harvest
narrows items; only a fact closes them.

**Why.** Reading a source because an item needs it finds one passage and misses the rest;
listing and harvesting the source once gives every later item the same tested rows, and
the column per version keeps a version difference from being read as a contradiction.

## 4. Mechanism discovery by self-registration and fan-in (T156)

**The rule.** The shared mechanisms of a legacy core - extension points many areas use
(an audit trail, a codec registry, a routing table) - are found by **two deterministic
signals**, not by reading business processes:

- **self-registration**: the calls that register a piece at load time (initialization
  sections, static constructors, module registries), found by a scan;
- **fan-in**: the shared units that many others import or call, counted by a scan of the
  import clauses or the code graph (T07).

Each mechanism found gets one box on the map (T63) and one section in a mechanisms
registry: the evidence from the scan, the documents that exist, its status, the next step
to map. The scan script is kept so the counts can be re-run; growing the map means adding
a registry section and a box.

**Why.** Business-process mapping finds the areas; it misses what crosses them. In the
source case the step a person had to explain by hand (where an audit entry is written for
every area) was a self-registering mechanism with a high fan-in - visible to a scan,
invisible to a process map.
