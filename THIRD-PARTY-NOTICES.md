# Third-party notices

**Scope**: method

What this kit owes to others, and how. Kept by whoever edits the kit; checked before every
release (see [AGENTS.md](AGENTS.md), "Before every commit").

## Ideas adapted, no code or text copied

### harness-kit

- **Source**: [github.com/romabeckman/harness-kit](https://github.com/romabeckman/harness-kit),
  version 1.3.2, MIT License, Copyright (c) 2026 Romario Beckman.
- **What the kit took**: techniques, restated in the kit's own words and fitted to its
  owner-in-command model. They are the Socratic risk review and the adversarial review
  ([`delivery-gates`](skills/delivery-gates/SKILL.md)), the self-evaluation loop
  ([`evaluate-harness`](skills/evaluate-harness/SKILL.md)), REFACTOR as its own step and the
  rework log ([`test-gate`](skills/test-gate/SKILL.md)), the safety parts of agent runs
  ([`front-protocol` agent-runs](skills/front-protocol/references/agent-runs.md)), dual-mode
  skills ([AUTHORING](docs/AUTHORING.md)), and the plugin folder layout. Each place says
  so where it uses one.
- **What the kit did not take**: no source code (its SDK is TypeScript, the kit's runtime is
  Python written for the kit), no document copied whole or in part, no image.
- **How this was checked** (2026-11-15): every text and code file of the kit was compared
  with every file of harness-kit 1.3.2 by shared runs of ten consecutive words. No kit
  file shares three or more. The method found 320 shared runs in a known self-copy, so it
  does detect copying.
- **Its licence**, kept here as a courtesy and so the notice travels with any later reuse:

```text
MIT License

Copyright (c) 2026 Romario Beckman

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### BMAD-METHOD

- **Source**: [github.com/bmad-code-org/BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD),
  commit `e435a225`, MIT License, Copyright (c) 2025 BMad Code, LLC. Its licence file also
  carries a trademark notice: BMad, BMad Method and BMad Core are trademarks of BMad Code,
  LLC; the kit uses the names only to say where the idea came from.
- **What the kit took**: one idea - before any implementation, a unit of work is validated
  by a reader with a fresh context, against what it must cover, the decisions it cites and
  its real prerequisites (the validation checks of that project's product-owner agent). In
  the kit it is the independent reader of the execution card
  ([`change-gate`, batch execution](skills/change-gate/references/batch-execution.md),
  section 1.6, T138).
- **How it reached the kit**: case zero compared the kit with BMAD-METHOD, adopted this one
  mechanism in its own words for its own execution card, and tested it on a real card. The
  kit's text was written from that case's adaptation.
- **What the kit did not take**: no source code, no document copied whole or in part.
- **How this was checked** (2026-11-30): the kit's section was written without opening the
  BMAD-METHOD files; the repository, the commit, the licence and the copyright line were
  confirmed on the project's public page that day. The same day every tracked file of the
  kit (323) was compared with every text file of BMAD-METHOD at that commit (688) by shared
  runs of ten consecutive words. Section 1.6 shares one run: the repository's address. The
  other prose shares only that address, the trademark sentence quoted above and the
  standard MIT text (the harness-kit licence below is the same text). 35 code files share
  runs that are the language's own boilerplate - import lines, the script-folder path
  idiom, regular-expression literals, an HTML head, SVG marker attributes; the longest is
  a five-line function that skips a document's front matter, in `runtime/memory_index.py`
  (15 runs), written the usual way in both projects. A BMAD-METHOD file planted as a kit
  file gave 1,225 shared runs, so the method does detect copying. The person's read that
  [AGENTS.md](AGENTS.md) asks for before a release is still owed.
- **Its licence**: the MIT License, as published in that repository's `LICENSE` file, with
  the copyright line above.

## Tools the kit uses but does not ship

The adopter installs these; nothing of them is inside the kit.

| Tool | Used by | How it enters | Licence |
|---|---|---|---|
| Playwright | [`runtime/browser/`](runtime/browser/README.md) | optional peer dependency, installed by the adopter | Apache-2.0 |
| graphifyy (the `graphify` CLI) | [`runtime/graph/`](runtime/graph/README.md) | pinned in `requirements.txt`, installed by the adopter | to be confirmed on its package page before each release |
| git, svn, the GitHub CLI | several runtime tools | called on the adopter's machine | each tool's own |

## Used to test the kit, not shipped

- `spring-petclinic/spring-framework-petclinic` (Apache-2.0): the legacy exit test 3b
  ([EK#22](DECISIONS.md)) ran on a shallow clone outside the kit.

## Never shipped

`_intake/` holds raw material gathered for distillation, including a full copy of
harness-kit and case content. It is git-ignored and skipped by the lint, and it must never
enter the kit's repository or a release.
