# Version stack gate and legacy design minimum

**Scope**: method

Companion of the [`change-gate`](../SKILL.md) skill. Two rules that run before and during
the single pass when the code belongs to a product with several maintained versions or to
a large legacy code base: the **version stack gate** (T147) and the **legacy design
minimum** (T152). Both are `candidate` ([labels](../../../docs/MATURITY.md)): they ran in
one case and fit only some projects - one version line and a young code base need neither.

## 1. Version stack gate (T147)

**The rule.** Before an agent proposes or changes code, it resolves **which version** the
code belongs to, reads **that version's stack profile**, says so in the first line of its
answer, and stays inside the profile.

1. **Resolve the version** from where the code lives: the version-control URL or branch,
   the folder, the project row of the registry. Ask only when none of them settles it.
2. **Read the profile.** One stack profile per version (or per project, for a project
   with one line), in one fixed place of the knowledge base, for example
   `<project>/_REGISTRY/STACK.md`. Its front matter holds the values - language and
   compiler edition, build tool, framework and library versions, the asset tree - and the
   file each value was read from; its body holds the rules of that version. A client
   overlay inherits the profile of the version it sits on.
3. **Stamp the first answer** with one line: `Version: <project> <version> - stack
   profile <path>`. A reader sees at once which rules the answer followed.
4. **Stay inside the profile.** No library, syntax or API the profile's versions do not
   ship. A backport is also checked against the lower version's profile.
5. **The profile is checked against the code.** A small script re-reads the values from
   the build files and fails on any difference; a matrix of all versions is generated
   from the profiles, never typed.
6. **Agents and skills never hard-code a version.** They cite the gate; the version lives
   in the profile only.

**Why.** In the source case, guidance written per version had drifted: skills named a
compiler edition several releases behind the one the build used, and a library version no line
shipped. Every answer built on them was quietly wrong. One profile per version, checked
against the build files, gives one place to be right.

**Not this.** The gate does not compare versions - that is the cross-version drift reading
(T35). It does not pick the version for the person: when the code cannot be placed, the
agent asks.

## 2. Legacy design minimum (T152)

**The rule.** In a legacy code base the target is not a pure design principle set. It is
three things, checked by the review: **placement, the extension point, the seam**.

| Concern | The minimum |
|---|---|
| **Placement** | One unit, one subject. New code goes into the unit of its own area, never into the unit that happens to be open or convenient; when no unit fits, create a small one. Placement is the first thing a review checks |
| **Extension** | Extend through the extension points the code already has - registries, an override folder, class or procedure variables, routing tables - never by editing shared code for one client or by copying a shared unit. Additive over rewriting an execution path |
| **Substitution** | A descendant keeps the contract of its base class, because shared engines use it through the base. A test fake may break it, inside the test kit only |
| **Small interfaces** | A caller depends on the smallest call set it uses, not on a whole unit |
| **Seams** | Depending on concrete units is fine where that is the house idiom; invert only at the seams a test or a second engine needs |

**The legacy clause.** When the existing structure blocks the principle (a unit that does
everything, a duplicated tree, a shared class with no seam), **do not refactor the legacy
to comply**. Put the new code in the right place, keep the change additive, and record the
blocker in the change's folder (its plan, spec or memory log) so the exception is visible.
A refactoring is a change of its own, decided by the owner.

**Why.** In the source case a delete for one area was written into a helper unit of
another area because that unit was already open; the review had no rule to point at. The
minimum gives the review that rule without asking a thirty-year-old code base to become
something it is not.

**Where it meets the gate.** The plan's placement section names the unit and the extension
point ([modes](modes.md)); the result review checks them
([`result-review`](../../result-review/SKILL.md)); a structural blocker found during the
pass is a finding in the work log, never a silent refactoring (T34, anti-patch).
