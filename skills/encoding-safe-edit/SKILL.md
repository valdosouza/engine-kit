---
name: encoding-safe-edit
description: Use when a source file kept in a legacy code page (not UTF-8) must be edited, or when accents turn into replacement characters - "the accents broke", "edit this old source file", "repair the corrupted file". Detect before the edit, edit in the file's own encoding, check the bytes after, repair from an intact copy. Never converts an encoding as a side effect.
---

# Skill: Encoding-safe edit (a legacy code page survives the assistant)

**Scope**: method
**Maturity**: candidate

Ran in one case, as a mandatory step before every edit of its legacy sources; optional: only
a tree that keeps files outside UTF-8 needs it.

**When to use**: before the first edit of any source file of a tree older than UTF-8; when a
diff shows accented lines changed that nobody touched; when a file shows replacement
characters; "is this file safe to edit?", "the accents broke again", "repair it".
**Not for**: a tree that is UTF-8 or ASCII by rule - the
[encoding guard](../../runtime/guards/README.md) hook covers it; converting a tree to UTF-8
(a decision of the owner, with its own plan); binary resource files (the tool that owns
them edits them).
**Real origin**: case zero - the modernization of a legacy business application whose
sources mix a single-byte code page without any mark, UTF-8 with a mark in a few files, and
binary resource files. The standard edit tools of an assistant write UTF-8: one edit turned
every accented character of a file into the replacement character, and the bytes that were
there cannot be computed back. The protocol below is what stopped it; the repair exists
because it had already happened.
**Parts**: T144 `candidate` - the protocol ran in one case, with inline shell commands; the
script [`runtime/guards/codepage.py`](../../runtime/guards/codepage.py) is the kit's own
form of them (tested, not yet run in a case).
**Works with**: the [`build-cleaner`](../../agents/build-cleaner.md) agent (every file it
edits passes here), [`change-gate`](../change-gate/SKILL.md) (the single pass writes each
file once - through this protocol), the [encoding guard](../../runtime/guards/README.md)
(the hook for the UTF-8 side of the tree).
**Changelog**: 2026-11-30 - first version, from case zero's edit protocol.

---

## The principle

**The replacement character is a one-way door.** U+FFFD (the bytes `EF BF BD`) is what a
decoder writes where it could not read a byte; the byte is gone. So the order is fixed:
**detect** the file's encoding from its bytes, **edit** in that encoding, **check** the
bytes afterwards - and never let a tool that saves in its own default encoding touch a file
that is not in it.

| Word | Meaning |
|---|---|
| Legacy file | a text file that is not valid UTF-8: a single-byte code page, with no mark |
| Intact copy | a copy of the file with no replacement character: an editor's backup, or the VCS's export of an earlier revision, taken **as bytes** |
| Skeleton | a line with every non-ASCII character read as one mark - what survives the damage, and what matches a damaged line to its intact one |

## 1. Detect before the edit

```text
python runtime/guards/codepage.py detect <file>...
```

| Answer | What it means | How to edit |
|---|---|---|
| `ascii` | no byte above 127: the file does not say which encoding its tree uses | any tool, **as long as the new text is ASCII**; otherwise as the tree's encoding (section 2) |
| `utf-8`, `utf-8-bom` | valid UTF-8, without or with the mark | the standard edit tools; check after (section 3) |
| `legacy` | not valid UTF-8 | **never** the standard edit tools: section 2 |
| `binary`, `utf-16` | not a text file an assistant edits | the tool that owns the format |
| `DAMAGED: n U+FFFD` | the damage already happened | repair first (section 4) |

Detect **each file, each time**: one tree mixes the kinds, and a file changes kind when
someone converts it. A list of "the UTF-8 files" kept in the project's notes is a help,
never a substitute.

## 2. Edit in the file's own encoding

```text
python runtime/guards/codepage.py replace <file> --old "<text>" --new "<text>" [--codepage cp1252]
python runtime/guards/codepage.py replace <file> --old-file old.txt --new-file new.txt
```

- The replacement is made **on the bytes**: every other byte of the file stays as it was,
  the new text takes the file's line endings, and the file keeps its encoding and its mark.
- It is refused - and the file left as it was - when the old text is not found exactly once
  (`--count N` for more), when the new text has a character the file's encoding cannot
  write, and when the file is pure ASCII and the new text is not (`--ascii-as legacy|utf-8`
  says which encoding the tree uses).
- **New text in a legacy file: prefer plain ASCII** - comments and messages without
  accents never meet the problem.
- Longer or accented texts go in `--old-file` and `--new-file` (UTF-8 files in a scratch
  folder): a command line is one more place where an accent gets lost.
- **Never convert an encoding as a side effect.** A deliberate conversion is a decision,
  recorded where the project keeps its rules, with the list of converted files.

## 3. Check after the edit - never skipped

```text
python runtime/guards/codepage.py scan <file or folder>... [--ext .src,.def]
```

Zero files damaged, or the edit is not done. After a session with many edits, scan the
whole tree. Then read the diff: it shows **only** the lines the change meant to touch - an
accented line nobody edited that appears in the diff is the damage, whatever the scan says
(a wrong code page writes a different accent, not a replacement character).

## 4. Repair from an intact copy

There is no conversion back: the file is rebuilt.

1. **Find an intact copy**, in this order: the editor's own backup beside the source (the
   most recent one that scans clean), then the VCS - export the last good revision **as
   bytes** (a redirect that re-encodes the output makes a second damaged copy).
2. **Back up the damaged file** outside the tree before writing anything.
3. **The dictionary technique**:

   ```text
   python runtime/guards/codepage.py repair <damaged> --from <intact copy> [--out <file>]
   ```

   Every damaged line is replaced by the intact line with the same skeleton, so the edits
   made since the intact copy are kept. It never writes in place: the result is
   `<damaged>.repaired`.
4. **Lines it could not match** are listed with their numbers: repair them by hand from the
   words the file itself uses - never by guessing - and ask the owner when a word is in
   doubt.
5. **The safety read**: the tool counts the lines whose skeleton differs from the intact
   copy. That number must be exactly the edits made since the copy; anything else is a
   line repaired wrong or an edit lost.
6. Put the repaired file in place, in the encoding the file had, and scan again.

## 5. The open editor

Tell the person whenever a file was repaired or edited on disk:

- An IDE tab keeps the old buffer: **close it without saving and reopen it**, or the next
  save writes the damage over the repair.
- A search tool that reads open buffers shows the old content after a repair: the proof is
  the scan of the bytes, never the search.
- Never save a tab that shows replacement characters or empty boxes.

## Anti-patterns

| Seen | Why it fails | Instead |
|---|---|---|
| The standard edit tool on a legacy file | it reads and writes UTF-8: every accent in the file is destroyed, not only the edited line | detect, then the byte-level replace |
| "It is a small edit" | the damage is per file, not per edit | the protocol on every file, every time |
| Converting the file to UTF-8 "to be safe" | the compiler, the visual designers and every other tool of that tree read the code page | a conversion is a decision with a list, never a side effect |
| Fixing replacement characters by retyping the accents from memory | a wrong word in a message or a field name ships | the dictionary technique; a person for what it leaves |
| Trusting a search that still shows the text | the search read the editor's buffer | scan the bytes |
| Skipping the check because the tool printed "clean" | a wrong code page writes a wrong accent, with no replacement character | read the diff: only the intended lines |

## Checklist before the hand-off

- [ ] Every file detected before its edit; no legacy file edited with a standard tool.
- [ ] Every edit made in the file's own encoding, with its line endings kept.
- [ ] The scan clean; the diff showing only the intended lines.
- [ ] A repair: the intact copy named, the damaged file backed up, the safety read matching the edits, the unmatched lines resolved with the owner.
- [ ] The person told to reopen any tab that held an edited or repaired file.
