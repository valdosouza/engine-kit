#!/usr/bin/env python3
"""codepage.py - safe edits of source files kept in a legacy code page (engine-kit runtime, guards, T144).

A source tree older than UTF-8 keeps its files in a single-byte code page, usually with no
mark that says so. An editor or an assistant that reads such a file as UTF-8 and saves it
back destroys every accented character for good: the byte becomes U+FFFD (the bytes
EF BF BD) and nothing can convert it back. This tool is the mechanical half of the
`encoding-safe-edit` skill: it detects before the edit, edits at the byte level, checks
after, and repairs from an intact copy.

Usage:
  python codepage.py detect  <file>...
  python codepage.py scan    <path>... [--ext .src,.def]
  python codepage.py replace <file> (--old TEXT | --old-file F) (--new TEXT | --new-file F)
                             [--codepage cp1252] [--count N] [--ascii-as legacy|utf-8]
  python codepage.py repair  <damaged> --from <intact copy> [--codepage cp1252] [--out FILE]
  scan, replace and repair also take [--events FILE] [--session ID] [--project KEY]

  detect   one line per file: ascii | utf-8 | utf-8-bom | utf-16 | binary | legacy, with its
           line endings; `legacy` = not valid UTF-8: a single-byte code page
  scan     the files that hold U+FFFD, with the count; a folder is walked (--ext filters)
  replace  replaces OLD by NEW in the file's own encoding. The replacement is made on the
           bytes, so every other byte of the file stays as it was; NEW takes the file's
           line endings. Refused when OLD is not found exactly --count times (default 1),
           when NEW cannot be written in the file's encoding, when the file is binary or
           UTF-16, and when NEW is not ASCII and the file is pure ASCII (it does not say
           which encoding its tree uses: --ascii-as tells)
  repair   rebuilds a damaged file from an intact copy by the dictionary technique: a
           damaged line (one holding U+FFFD) is replaced by the intact line with the same
           skeleton (every non-ASCII character read as one mark). Lines with no match are
           listed for a person. Writes <damaged>.repaired (or --out), never in place

Exit codes: 0 done and clean; 1 a finding (U+FFFD found, lines left unrepaired, a refused
replace); 2 usage (a missing file, a bad option).

The event log (--events, the case's file; runtime/events): a scan that finds damage and a
refused replace or repair append `guard.fired` (which act, why, how many - never a path or
a text); a repair appends `encoding.repaired` (lines repaired, lines left). A log that
cannot be written costs one printed line and changes neither the answer nor the exit code.

Python 3.8+, standard library only; runs under `python -I`.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EVENTS_DIR = os.path.join(os.path.dirname(HERE), 'events')
FFFD = b'\xef\xbf\xbd'
BOM8 = b'\xef\xbb\xbf'
DEFAULT_CODEPAGE = 'cp1252'


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def record(args, kind, **data):
    """One line in the case's event log, when the call names one (--events): counts and ids only."""
    if not getattr(args, 'events', None):
        return
    try:
        if EVENTS_DIR not in sys.path:
            sys.path.insert(0, EVENTS_DIR)
        import events as event_log
    except ImportError as exc:
        print('events: %s not recorded - %s' % (kind, exc))
        return
    event_log.try_emit(args.events, kind, session=args.session, project=args.project, tool='codepage', data=data)


def refused(args, why, message):
    """A refusal: the printed reason, exit 1 and, with --events, one `guard.fired` line."""
    print('REFUSED: ' + message)
    record(args, 'guard.fired', guard='codepage', on=args.cmd, stopped=True, why=why)
    return 1


def kind_of(raw):
    """ascii | utf-8 | utf-8-bom | utf-16 | binary | legacy."""
    if raw.startswith(BOM8):
        return 'utf-8-bom'
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return 'utf-16'
    if b'\x00' in raw:
        return 'binary'
    try:
        raw.decode('ascii')
        return 'ascii'
    except UnicodeDecodeError:
        pass
    try:
        raw.decode('utf-8')
        return 'utf-8'
    except UnicodeDecodeError:
        return 'legacy'


def endings_of(raw):
    crlf = raw.count(b'\r\n')
    lf = raw.count(b'\n') - crlf
    if crlf and lf:
        return 'mixed'
    return 'crlf' if crlf else ('lf' if lf else 'none')


def codec_of(kind, codepage):
    return {'ascii': codepage, 'legacy': codepage, 'utf-8': 'utf-8', 'utf-8-bom': 'utf-8'}.get(kind)


def cmd_detect(args):
    code = 0
    for path in args.files:
        if not os.path.isfile(path):
            print('%s: not found' % path)
            code = 2
            continue
        raw = read(path)
        kind = kind_of(raw)
        note = ''
        if kind == 'legacy':
            note = ' - a single-byte code page: never save it through a tool that writes UTF-8'
        elif kind in ('binary', 'utf-16'):
            note = ' - do not edit as text'
        marks = raw.count(FFFD)
        print('%s: %s, line endings %s%s%s' % (path, kind, endings_of(raw), note,
                                              ' / DAMAGED: %d U+FFFD' % marks if marks else ''))
    return code


def walk(paths, exts):
    for path in paths:
        if os.path.isdir(path):
            for root, dirs, files in os.walk(path):
                dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
                for name in sorted(files):
                    if not exts or os.path.splitext(name)[1].lower() in exts:
                        yield os.path.join(root, name)
        else:
            yield path


def cmd_scan(args):
    exts = {e.strip().lower() for e in (args.ext or '').split(',') if e.strip()}
    found = files = 0
    for path in walk(args.paths, exts):
        if not os.path.isfile(path):
            print('%s: not found' % path)
            return 2
        files += 1
        marks = read(path).count(FFFD)
        if marks:
            found += 1
            print('%s: %d U+FFFD' % (path, marks))
    print('%d file(s) read, %d damaged' % (files, found))
    if found:
        record(args, 'guard.fired', guard='codepage', on='scan', stopped=False, findings=found, files=files)
    return 1 if found else 0


def text_arg(value, path):
    if path:
        with open(path, encoding='utf-8-sig', newline='') as f:
            return f.read()
    return value


def cmd_replace(args):
    if not os.path.isfile(args.file):
        print('%s: not found' % args.file)
        return 2
    try:
        old, new = text_arg(args.old, args.old_file), text_arg(args.new, args.new_file)
    except OSError as exc:
        print('cannot read the text: %s' % exc)
        return 2
    if not old:
        print('the text to replace is empty')
        return 2
    raw = read(args.file)
    kind = kind_of(raw)
    codec = codec_of(kind, args.codepage)
    if codec is None:
        return refused(args, 'not-text', '%s is %s - not edited as text' % (args.file, kind))
    if raw.count(FFFD):
        return refused(args, 'damaged', '%s already holds %d U+FFFD - repair it first' % (args.file, raw.count(FFFD)))
    if kind == 'ascii':
        # a pure ASCII file does not say which encoding its tree uses: non-ASCII text enters only when told
        if args.ascii_as:
            codec = args.codepage if args.ascii_as == 'legacy' else 'utf-8'
        elif any(ord(c) > 127 for c in new):
            return refused(args, 'ascii-file', '%s is pure ASCII and the new text is not - write it in ASCII, or say '
                           'which encoding the tree uses with --ascii-as legacy|utf-8' % args.file)
    eol = b'\r\n' if endings_of(raw) in ('crlf', 'mixed') else b'\n'
    try:
        old_b = old.replace('\r\n', '\n').encode(codec).replace(b'\n', eol)
        new_b = new.replace('\r\n', '\n').encode(codec).replace(b'\n', eol)
    except (UnicodeEncodeError, LookupError) as exc:
        return refused(args, 'not-in-encoding', 'the text cannot be written in %s (%s) - use characters the file\'s '
                       'encoding has, or plain ASCII' % (codec, exc))
    seen = raw.count(old_b)
    if seen != args.count:
        return refused(args, 'count', 'the text to replace occurs %d time(s) in %s, expected %d'
                       % (seen, args.file, args.count))
    out = raw.replace(old_b, new_b)
    with open(args.file, 'wb') as f:
        f.write(out)
    after = kind_of(out)
    flipped = (kind == 'legacy' and after == 'utf-8') or (kind in ('utf-8', 'utf-8-bom') and after == 'legacy')
    ok = out.count(FFFD) == 0 and not flipped
    print('%s: %d replacement(s) in %s (%s), %d -> %d bytes, %s'
          % (args.file, seen, codec, kind, len(raw), len(out), 'clean' if ok else 'CHECK THE FILE: it reads as %s now' % after))
    if not ok:
        record(args, 'guard.fired', guard='codepage', on='replace', stopped=False, why='reads-otherwise')
    return 0 if ok else 1


def skeleton(line):
    """A line with every non-ASCII character read as one mark: what survives the damage."""
    return ''.join(c if ord(c) < 128 else '#' for c in line)


def cmd_repair(args):
    for path in (args.damaged, args.intact):
        if not os.path.isfile(path):
            print('%s: not found' % path)
            return 2
    intact_raw, damaged_raw = read(args.intact), read(args.damaged)
    if intact_raw.count(FFFD):
        return refused(args, 'intact-damaged', 'the intact copy %s holds %d U+FFFD itself - take an older one'
                       % (args.intact, intact_raw.count(FFFD)))
    try:
        intact = intact_raw.decode(args.codepage if kind_of(intact_raw) in ('legacy', 'ascii') else 'utf-8-sig')
        damaged = damaged_raw.decode('utf-8-sig')
    except (UnicodeDecodeError, LookupError) as exc:
        print('cannot read the copies: %s' % exc)
        return 2
    eol = '\r\n' if endings_of(intact_raw) in ('crlf', 'mixed') else '\n'
    words = {}
    for line in intact.replace('\r\n', '\n').split('\n'):
        words.setdefault(skeleton(line), set()).add(line)
    out, repaired, left = [], 0, []
    for n, line in enumerate(damaged.replace('\r\n', '\n').split('\n'), 1):
        if '\ufffd' in line:
            match = words.get(skeleton(line))
            if match and len(match) == 1:
                line = next(iter(match))
                repaired += 1
            else:
                left.append((n, 'no intact line with this skeleton' if not match else 'more than one intact line fits'))
        out.append(line)
    target = args.out or args.damaged + '.repaired'
    codec = args.codepage if kind_of(intact_raw) in ('legacy', 'ascii') else 'utf-8'
    try:
        data = eol.join(out).encode(codec, errors='strict' if not left else 'replace')
    except UnicodeEncodeError as exc:
        return refused(args, 'not-in-encoding', 'a line that is not damaged cannot be written in %s (%s): write it '
                       'with characters the code page has' % (codec, exc))
    with open(target, 'wb') as f:
        f.write((BOM8 if intact_raw.startswith(BOM8) else b'') + data)
    edits = sum(1 for a, b in zip(intact.replace('\r\n', '\n').split('\n'), out) if skeleton(a) != skeleton(b))
    print('%s: %d line(s) repaired from %s, %d left' % (target, repaired, args.intact, len(left)))
    for n, why in left:
        print('  line %d: %s - repair it by hand, from the words the file uses, and ask when in doubt' % (n, why))
    print('safety read: %d line(s) differ from the intact copy beyond the accents (and %+d line(s) in length) - they '
          'must be exactly the edits made since that copy' % (edits, len(out) - len(intact.replace('\r\n', '\n').split('\n'))))
    record(args, 'encoding.repaired', repaired=repaired, left=len(left), edits=edits, codepage=codec)
    return 1 if left else 0


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except (ValueError, OSError):
            pass
    ap = argparse.ArgumentParser(description='Detect, scan, edit and repair source files kept in a legacy code page.')
    sub = ap.add_subparsers(dest='cmd')
    p = sub.add_parser('detect', help='the encoding and line endings of each file')
    p.add_argument('files', nargs='+')
    p = sub.add_parser('scan', help='the files that hold U+FFFD')
    p.add_argument('paths', nargs='+')
    p.add_argument('--ext', help='comma-separated extensions to read in a folder (default: every file)')
    p = sub.add_parser('replace', help='replace a text in the file\'s own encoding, on the bytes')
    p.add_argument('file')
    p.add_argument('--old')
    p.add_argument('--old-file', help='the text to replace, read from a UTF-8 file')
    p.add_argument('--new', default='')
    p.add_argument('--new-file', help='the new text, read from a UTF-8 file')
    p.add_argument('--codepage', default=DEFAULT_CODEPAGE, help='the code page of a legacy file (default %s)' % DEFAULT_CODEPAGE)
    p.add_argument('--count', type=int, default=1, help='how many times the text must occur (default 1)')
    p.add_argument('--ascii-as', choices=('legacy', 'utf-8'),
                   help='the encoding a pure ASCII file takes when the new text is not ASCII')
    p = sub.add_parser('repair', help='rebuild a damaged file from an intact copy')
    p.add_argument('damaged')
    p.add_argument('--from', dest='intact', required=True, help='an intact copy: an editor backup or a VCS export, as bytes')
    p.add_argument('--codepage', default=DEFAULT_CODEPAGE)
    p.add_argument('--out', help='where to write (default: <damaged>.repaired)')
    for name in ('scan', 'replace', 'repair'):
        p = sub.choices[name]
        p.add_argument('--events', help='the case\'s event log: a finding, a refusal or a repair appends one line')
        p.add_argument('--session', help='the session that runs the tool, for that line')
        p.add_argument('--project', help='the project the files belong to, for that line')
    args = ap.parse_args(argv)
    if args.cmd is None:
        ap.print_usage()
        return 2
    return {'detect': cmd_detect, 'scan': cmd_scan, 'replace': cmd_replace, 'repair': cmd_repair}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
