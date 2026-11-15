#!/usr/bin/env python3
"""publish_plan.py - the publish run of a front across several repositories, PREPARED
(engine-kit runtime, technique T97; the prepare-only rule is T29).

Reads a JSON config that lists the repositories of a front (local path, remote, branch,
commit message, base branch, host kind), inspects each one READ-ONLY and prints the exact
commands a person runs to publish it: untrack secret files, create the remote repository,
switch to the front's branch, add the changed files by path, commit, push, open the pull
request. It never runs a command that changes a repository, a remote or a host:

  git:  rev-parse, branch --show-current, status --porcelain (with --no-optional-locks, so
        not even the index stat cache is refreshed), ls-files, ls-tree, remote -v,
        rev-list --count against the remote-tracking refs already on disk (no fetch).
  svn:  info --xml, status --xml (local only, never -u).

Guards, per repository:
  * a secret file (.env, .env.* other than .env.example; configurable) tracked or staged
    -> the untrack commands come first and the plan is BLOCKED until a re-run finds it clean;
  * an unmerged / conflicted path -> BLOCKED;
  * uncommitted changes listed by path; `git add` names each path, never `.`, `-A` or `-a`;
  * the wrong branch (detached, or another branch than the base or the front's branch);
  * the remote missing -> its creation is prepared (`gh repo create` for github, a manual
    step otherwise); behind the remote branch -> the push would be refused.

Usage:
  python publish_plan.py --config FILE [--out FILE] [--shell posix|powershell]

Exit codes: 0 every repository READY or NOTHING to publish; 1 at least one BLOCKED,
NEEDS-INIT or ERROR (the others are still planned); 2 usage or config error.

Python 3.8+, standard library only.
"""

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

HOSTS = ('github', 'other', 'none')
VCS_KINDS = ('auto', 'git', 'svn')
DEFAULT_SECRETS = ['.env', '.env.*']
DEFAULT_ALLOWED = ['.env.example']
TIMEOUT = 120
KIT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ADD_CHUNK = 10
SAFE_ARG = re.compile(r'^[A-Za-z0-9_./:=+-]+$')

READY, NOTHING, BLOCKED, NEEDS_INIT, ERROR = 'READY', 'NOTHING', 'BLOCKED', 'NEEDS-INIT', 'ERROR'


class ConfigError(Exception):
    """The config file is missing, unreadable or incomplete."""


class InspectError(Exception):
    """A read-only command failed."""


# ---------------------------------------------------------------- config

def load_config(path):
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
    except OSError as exc:
        raise ConfigError('cannot read %s: %s' % (path, exc))
    except ValueError as exc:
        raise ConfigError('%s is not valid JSON: %s' % (path, exc))
    if not isinstance(data, dict) or not isinstance(data.get('repositories'), list) or not data['repositories']:
        raise ConfigError('the config needs a non-empty "repositories" list')
    defaults = data.get('defaults') or {}
    if not isinstance(defaults, dict):
        raise ConfigError('"defaults" must be an object')
    base_dir = os.path.dirname(os.path.abspath(path))
    secrets = data.get('secret_patterns', DEFAULT_SECRETS)
    allowed = data.get('secret_allowed', DEFAULT_ALLOWED)
    for key, value in (('secret_patterns', secrets), ('secret_allowed', allowed)):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ConfigError('"%s" must be a list of file-name patterns' % key)
    repos, names = [], set()
    for index, raw in enumerate(data['repositories'], 1):
        if not isinstance(raw, dict):
            raise ConfigError('repository %d is not an object' % index)
        r = dict(defaults)
        r.update(raw)
        if not r.get('path'):
            raise ConfigError('repository %d has no "path"' % index)
        r['path'] = os.path.normpath(os.path.join(base_dir, r['path']))
        r.setdefault('name', os.path.basename(r['path'].rstrip('/\\')) or r['path'])
        r.setdefault('vcs', 'auto')
        r.setdefault('remote', 'origin')
        r.setdefault('base', 'main')
        r.setdefault('host', 'none')
        r.setdefault('visibility', 'private')
        if r['vcs'] not in VCS_KINDS:
            raise ConfigError('%s: "vcs" must be one of %s' % (r['name'], ', '.join(VCS_KINDS)))
        if r['host'] not in HOSTS:
            raise ConfigError('%s: "host" must be one of %s' % (r['name'], ', '.join(HOSTS)))
        if not r.get('message') or not isinstance(r['message'], str):
            raise ConfigError('%s: no commit "message"' % r['name'])
        if r['name'] in names:
            raise ConfigError('repository name %r appears twice; give each a "name"' % r['name'])
        names.add(r['name'])
        repos.append(r)
    return {'front': data.get('front', ''), 'repositories': repos,
            'secret_patterns': secrets, 'secret_allowed': allowed}


# ---------------------------------------------------------------- helpers

def run_read(cmd, cwd, ok_codes=(0,)):
    """Run a READ-ONLY command and return its stdout; InspectError on failure."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0', LC_ALL='C')
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
    except FileNotFoundError:
        raise InspectError('%s not found on PATH' % cmd[0])
    except subprocess.TimeoutExpired:
        raise InspectError('%s timed out after %d s' % (' '.join(cmd[:3]), TIMEOUT))
    if proc.returncode not in ok_codes:
        err = proc.stderr.decode('utf-8', 'replace').strip().splitlines()
        raise InspectError('%s failed: %s' % (' '.join(cmd[:4]), err[-1] if err else 'exit %d' % proc.returncode))
    return proc.stdout.decode('utf-8', 'replace'), proc.returncode


def is_secret(path, patterns, allowed):
    name = path.replace('\\', '/').rstrip('/').rsplit('/', 1)[-1]
    if any(fnmatch.fnmatchcase(name, a) for a in allowed):
        return False
    return any(fnmatch.fnmatchcase(name, p) for p in patterns)


def redact(url):
    """A remote URL without any user:password@ part."""
    return re.sub(r'^([a-zA-Z][a-zA-Z0-9+.-]*://)[^@/]+@', r'\1', url or '')


def web_url(url):
    """https://host/owner/name for an https, ssh or scp-like remote URL; None otherwise."""
    u = (url or '').strip()
    m = re.match(r'^[A-Za-z0-9_.-]+@([^:/]+):(?!//)(.+?)(?:\.git)?/?$', u)
    if not m:
        m = re.match(r'^(?:ssh|git|https?)://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$', u)
    return 'https://%s/%s' % (m.group(1), m.group(2)) if m else None


def github_slug(repo):
    if repo.get('github_repo'):
        return repo['github_repo']
    web = web_url(repo.get('remote_url'))
    if web:
        return web.split('/', 3)[3]
    return None


def quote(arg, shell):
    if SAFE_ARG.match(arg):
        return arg
    if shell == 'powershell':
        return "'" + arg.replace("'", "''") + "'"
    return "'" + arg.replace("'", "'\"'\"'") + "'"


def cmdline(args, shell):
    return ' '.join(quote(a, shell) for a in args)


def chunks(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def message_args(message):
    """-m per paragraph: git joins them with a blank line, and no shell needs a newline escape."""
    paragraphs = [p.strip() for p in re.split(r'\n\s*\n', message.strip()) if p.strip()]
    out = []
    for p in paragraphs:
        out += ['-m', p]
    return out


# ---------------------------------------------------------------- detection

def detect(path, vcs):
    if not os.path.isdir(path):
        return None, 'the folder does not exist'
    if vcs == 'git':
        return ('git', None) if os.path.exists(os.path.join(path, '.git')) or _git_inside(path) else (None, 'not a git working copy')
    if vcs == 'svn':
        return ('svn', None) if _svn_above(path) else (None, 'not an svn working copy')
    probe = os.path.abspath(path)
    while True:
        if os.path.exists(os.path.join(probe, '.git')):
            return 'git', None
        if os.path.isdir(os.path.join(probe, '.svn')):
            return 'svn', None
        parent = os.path.dirname(probe)
        if parent == probe:
            return None, 'not a git or svn working copy'
        probe = parent


def _git_inside(path):
    try:
        out, _ = run_read(['git', 'rev-parse', '--is-inside-work-tree'], path)
    except InspectError:
        return False
    return out.strip() == 'true'


def _svn_above(path):
    probe = os.path.abspath(path)
    while True:
        if os.path.isdir(os.path.join(probe, '.svn')):
            return True
        parent = os.path.dirname(probe)
        if parent == probe:
            return False
        probe = parent


# ---------------------------------------------------------------- git

def git(path, *args, ok_codes=(0,)):
    return run_read(['git', '--no-optional-locks', '-c', 'core.quotepath=off'] + list(args), path, ok_codes)


def parse_porcelain(text):
    """git status --porcelain=v1 -z -> [(XY, path, original or None)]."""
    entries, parts, i = [], text.split('\0'), 0
    while i < len(parts):
        rec = parts[i]
        i += 1
        if len(rec) < 4:
            continue
        xy, path, orig = rec[:2], rec[3:], None
        if xy[0] in 'RC':
            orig = parts[i] if i < len(parts) else None
            i += 1
        entries.append((xy, path, orig))
    return entries


def inspect_git(repo, patterns, allowed):
    path = repo['path']
    facts = {'vcs': 'git'}
    top, _ = git(path, 'rev-parse', '--show-toplevel')
    prefix, _ = git(path, 'rev-parse', '--show-prefix')
    facts['toplevel'] = top.strip()
    facts['is_root'] = prefix.strip() == ''
    _, code = git(path, 'rev-parse', '--verify', '-q', 'HEAD', ok_codes=(0, 1, 128))
    facts['unborn'] = code != 0
    branch, _ = git(path, 'branch', '--show-current')
    facts['current'] = branch.strip()
    _, code = git(path, 'rev-parse', '--verify', '-q', 'refs/heads/' + repo.get('branch', ''), ok_codes=(0, 1, 128))
    facts['branch_exists'] = bool(repo.get('branch')) and code == 0
    status, _ = git(path, 'status', '--porcelain=v1', '-z', '--untracked-files=all')
    facts['entries'] = parse_porcelain(status)
    index, _ = git(path, 'ls-files', '-z')
    in_index = [p for p in index.split('\0') if p]
    in_head = set()
    if not facts['unborn']:
        tree, _ = git(path, 'ls-tree', '-r', '--name-only', '-z', 'HEAD')
        in_head = {p for p in tree.split('\0') if p}
    facts['secrets_tracked'] = sorted(p for p in in_index if is_secret(p, patterns, allowed) and p in in_head)
    facts['secrets_staged'] = sorted(p for p in in_index if is_secret(p, patterns, allowed) and p not in in_head)
    facts['secrets_leaving'] = sorted(p for p in in_head if is_secret(p, patterns, allowed) and p not in in_index)
    remotes, _ = git(path, 'remote', '-v')
    urls = {}
    for line in remotes.splitlines():
        bits = line.split()
        if len(bits) >= 2 and bits[0] not in urls:
            urls[bits[0]] = bits[1]
    facts['remotes'] = urls
    facts['remote_url'] = urls.get(repo['remote'])
    facts['ahead'] = facts['behind'] = None
    facts['compared_with'] = None
    if facts['remote_url'] and not facts['unborn']:
        local = 'refs/heads/' + repo['branch'] if facts['branch_exists'] else 'HEAD'
        for candidate in (repo.get('branch'), repo['base']):
            if not candidate:
                continue
            ref = 'refs/remotes/%s/%s' % (repo['remote'], candidate)
            _, code = git(path, 'rev-parse', '--verify', '-q', ref, ok_codes=(0, 1, 128))
            if code == 0:
                counts, _ = git(path, 'rev-list', '--left-right', '--count', '%s...%s' % (local, ref))
                ahead, behind = counts.split()
                facts['ahead'], facts['behind'] = int(ahead), int(behind)
                facts['compared_with'] = '%s/%s' % (repo['remote'], candidate)
                break
    return facts


def plan_git(repo, facts, patterns, allowed, shell):
    guards, steps, notes = [], [], []
    branch, base, remote, host = repo.get('branch'), repo['base'], repo['remote'], repo['host']
    if not branch:
        return {'status': ERROR, 'guards': [('BLOCK', 'no "branch" in the config for a git repository')],
                'steps': [], 'notes': [], 'changes': []}
    if not facts['is_root']:
        guards.append(('WARN', 'the path is inside the working copy whose root is %s: paths below are relative to that root'
                       % facts['toplevel']))

    untrack = facts['secrets_tracked'] + facts['secrets_staged']
    for p in facts['secrets_tracked']:
        guards.append(('BLOCK', 'secret file tracked: %s (it is in the last commit and stays in history: rotate its values)' % p))
    for p in facts['secrets_staged']:
        guards.append(('BLOCK', 'secret file staged: %s' % p))
    for p in facts['secrets_leaving']:
        guards.append(('INFO', 'secret file leaves the tree with this commit: %s (history keeps it: rotate its values)' % p))

    unmerged = [p for xy, p, _ in facts['entries'] if 'U' in xy or xy in ('AA', 'DD')]
    for p in unmerged:
        guards.append(('BLOCK', 'unmerged path: %s (finish the merge first)' % p))

    changes, to_add, staged_only, loose_secrets = [], [], [], []
    for xy, p, orig in facts['entries']:
        shown = '%s -> %s' % (orig, p) if orig else p
        changes.append((xy, shown))
        if is_secret(p, patterns, allowed):
            if xy == '??':
                loose_secrets.append(p)
            continue
        if p in unmerged:
            continue
        if xy == '??' or xy[1] != ' ':
            to_add.append(p)
        else:
            staged_only.append(p)
    for p in loose_secrets:
        guards.append(('WARN', 'secret file not ignored: %s (left out of the commit; add it to .gitignore)' % p))
    if changes:
        guards.append(('INFO', 'uncommitted changes: %d path(s), listed below' % len(changes)))
    if staged_only:
        guards.append(('INFO', 'already staged before this plan: %d path(s); the commit takes them too' % len(staged_only)))

    current = facts['current']
    if not current:
        guards.append(('WARN', 'detached HEAD: the switch below starts the branch from this commit'))
    elif current != branch and current != base:
        guards.append(('WARN', "on branch '%s', neither the base '%s' nor the front's '%s': the switch carries the "
                       "uncommitted changes over; check that they belong to this front" % (current, base, branch)))
    elif current != branch:
        guards.append(('INFO', "on the base '%s'; the plan publishes on '%s'" % (base, branch)))

    remote_url = facts['remote_url']
    if remote_url and repo.get('remote_url') and web_url(remote_url) != web_url(repo['remote_url']):
        guards.append(('WARN', "remote '%s' points to %s, the config says %s" % (remote, redact(remote_url), redact(repo['remote_url']))))
    if host != 'none' and not remote_url:
        guards.append(('WARN', "remote '%s' missing: its creation is prepared below" % remote))
    if facts['behind']:
        guards.append(('WARN', 'behind %s by %d commit(s) (as of the last fetch): integrate before the push, or it is refused'
                       % (facts['compared_with'], facts['behind'])))
    if remote_url and facts['compared_with'] is None and not facts['unborn']:
        notes.append("no remote-tracking ref for '%s' or '%s' on disk: ahead/behind unknown (run `git fetch %s` to refresh)"
                     % (branch, base, remote))

    def add(kind, args, why=''):
        steps.append({'kind': kind, 'cmd': cmdline(args, shell) if isinstance(args, list) else args, 'why': why})

    add('cd', ['cd', repo['path']])
    for p in untrack:
        add('untrack', ['git', 'rm', '--cached', '--', p], 'take the secret file out of the index; the file stays on disk')
    if untrack:
        add('note', 'add the secret file names to .gitignore, then re-run publish_plan.py: the steps below wait for BLOCKED to clear')

    if host != 'none' and not remote_url:
        if host == 'github':
            slug = github_slug(repo)
            if not slug:
                guards.append(('WARN', 'no "github_repo" (owner/name) in the config: replace <owner>/<name>'))
            add('remote', ['gh', 'repo', 'create', slug or '<owner>/<name>', '--' + repo['visibility'],
                           '--source', '.', '--remote', remote], 'create the repository on GitHub and add the remote')
        else:
            add('manual', 'create the repository on the host (%s)' % repo['visibility'])
            add('remote', ['git', 'remote', 'add', remote, repo.get('remote_url') or '<url>'])
            if not repo.get('remote_url'):
                guards.append(('WARN', 'no "remote_url" in the config: replace <url>'))

    has_commit = bool(to_add or staged_only or facts['secrets_leaving'] or untrack)
    to_push = (facts['branch_exists'] and (facts['ahead'] is None or facts['ahead'] > 0)) or has_commit
    if current != branch:
        if facts['branch_exists']:
            add('switch', ['git', 'switch', branch])
        elif has_commit:
            add('switch', ['git', 'switch', '-c', branch])
    for group in chunks(to_add, ADD_CHUNK):
        add('add', ['git', 'add', '--'] + group)
    if has_commit:
        add('check', ['git', 'diff', '--cached', '--name-status'], 'read: the staged list must match the paths above')
        add('commit', ['git', 'commit'] + message_args(repo['message']))
        if shell == 'powershell' and '"' in repo['message']:
            guards.append(('WARN', 'the message has double quotes, which Windows PowerShell 5.1 mangles for native commands: '
                           'use git commit -F <file> instead'))
    if host != 'none' and to_push:
        add('push', ['git', 'push', '-u', remote, branch])
        web = web_url(remote_url or repo.get('remote_url') or '')
        if branch == base:
            notes.append('the branch is the base (%s): pushed directly, no pull request' % base)
        elif host == 'github':
            title = repo.get('pr_title') or repo['message'].strip().splitlines()[0]
            body = repo.get('pr_body') or repo['message'].strip()
            add('pr', ['gh', 'pr', 'create', '--base', base, '--head', branch, '--title', title, '--body', body],
                'skip it if a pull request for this branch is already open: the push updated it')
            if not web and github_slug(repo):
                web = 'https://github.com/' + github_slug(repo)
            add('url', '%s/compare/%s...%s?expand=1' % (web or 'https://github.com/<owner>/<name>', base, branch),
                'without gh: open this page and create the pull request')
        else:
            add('manual', 'open a pull/merge request from %s into %s%s' % (branch, base, (' at ' + web) if web else ''))

    if any(g[0] == 'BLOCK' for g in guards):
        status = BLOCKED
    elif not has_commit and not (host != 'none' and to_push):
        status = NOTHING
    else:
        status = READY
    if status == NOTHING:
        steps = []
        notes.append('nothing to commit and nothing to push')
    return {'status': status, 'guards': guards, 'steps': steps, 'notes': notes, 'changes': changes,
            'current': current, 'remote_state': 'present' if remote_url else ('not used' if host == 'none' else 'missing')}


# ---------------------------------------------------------------- svn

SVN_CHANGED = {'modified': 'M', 'added': 'A', 'deleted': 'D', 'replaced': 'R', 'unversioned': '?',
               'missing': '!', 'conflicted': 'C', 'obstructed': '~', 'incomplete': '!'}


def inspect_svn(repo, patterns, allowed):
    path = repo['path']
    out, _ = run_read(['svn', 'info', '--xml', '--non-interactive', '.'], path)
    try:
        url = ET.fromstring(out.encode('utf-8')).findtext('entry/url') or ''
    except ET.ParseError as exc:
        raise InspectError('svn info --xml: unreadable output (%s)' % exc)
    out, _ = run_read(['svn', 'status', '-v', '--xml', '--non-interactive', '.'], path)
    try:
        tree = ET.fromstring(out.encode('utf-8'))
    except ET.ParseError as exc:
        raise InspectError('svn status --xml: unreadable output (%s)' % exc)
    entries = []
    for entry in tree.iter('entry'):
        st = entry.find('wc-status')
        p = (entry.get('path') or '').replace('\\', '/')
        if st is None or p in ('', '.'):
            continue
        entries.append((st.get('item', ''), st.get('props', 'none'), p, st.get('tree-conflicted') == 'true'))
    return {'vcs': 'svn', 'url': url, 'entries': entries}


def plan_svn(repo, facts, patterns, allowed, shell):
    guards, steps, notes, changes = [], [], [], []
    to_add, to_delete, to_commit, untrack, revert = [], [], [], [], []
    for item, props, p, tree_conflict in facts['entries']:
        versioned = item not in ('unversioned', 'ignored', 'external', 'none', '')
        secret = is_secret(p, patterns, allowed)
        if item == 'conflicted' or props == 'conflicted' or tree_conflict:
            guards.append(('BLOCK', 'conflicted path: %s (resolve it first)' % p))
        if secret and item == 'added':
            guards.append(('BLOCK', 'secret file scheduled for addition: %s' % p))
            revert.append(p)
            continue
        if secret and item == 'deleted':
            guards.append(('INFO', 'secret file leaves the repository with this commit: %s (history keeps it: rotate its values)' % p))
            changes.append(('D', p))
            to_commit.append(p)
            continue
        if secret and versioned:
            guards.append(('BLOCK', 'secret file versioned: %s (it is in the repository history: rotate its values)' % p))
            untrack.append(p)
            continue
        code = SVN_CHANGED.get(item)
        if not code and props in ('modified',):
            code = 'M'
        if not code:
            continue
        changes.append((code, p))
        if secret:
            if item == 'unversioned':
                guards.append(('WARN', 'secret file not ignored: %s (left out of the commit; set svn:ignore)' % p))
            continue
        if item == 'unversioned':
            to_add.append(p)
        elif item in ('missing', 'incomplete'):
            to_delete.append(p)
        to_commit.append(p)
    if changes:
        guards.append(('INFO', 'uncommitted changes: %d path(s), listed below' % len(changes)))
    if repo.get('branch') or repo['host'] != 'none':
        notes.append('svn: branch, base, remote and host are not used; the commit goes to %s' % (facts['url'] or 'the working copy URL'))

    def add(kind, args, why=''):
        steps.append({'kind': kind, 'cmd': cmdline(args, shell) if isinstance(args, list) else args, 'why': why})

    add('cd', ['cd', repo['path']])
    for p in revert:
        add('untrack', ['svn', 'revert', '--', p], 'unschedule the secret file; the file stays on disk')
    for p in untrack:
        add('untrack', ['svn', 'delete', '--keep-local', '--', p], 'the next commit removes it from the repository; the file stays on disk')
    if revert or untrack:
        add('note', 'set svn:ignore for the secret file names, then re-run publish_plan.py: the steps below wait for BLOCKED to clear')
    for group in chunks(to_add, ADD_CHUNK):
        add('add', ['svn', 'add', '--'] + group)
    for group in chunks(to_delete, ADD_CHUNK):
        add('add', ['svn', 'delete', '--'] + group)
    commit_paths = to_commit + untrack
    if commit_paths:
        add('check', ['svn', 'status'], 'read: the changes must match the paths above')
        add('commit', ['svn', 'commit'] + message_args(repo['message'])[:2] + ['--'] + commit_paths)
        if len(message_args(repo['message'])) > 2:
            guards.append(('WARN', 'svn takes one -m: the message was cut to its first paragraph; use svn commit -F <file> for all of it'))
    if any(g[0] == 'BLOCK' for g in guards):
        status = BLOCKED
    elif not commit_paths:
        status, steps = NOTHING, []
        notes.append('nothing to commit')
    else:
        status = READY
    return {'status': status, 'guards': guards, 'steps': steps, 'notes': notes, 'changes': changes,
            'current': facts['url'], 'remote_state': 'not used'}


# ---------------------------------------------------------------- plan

def plan_repo(repo, patterns, allowed, shell):
    kind, why = detect(repo['path'], repo['vcs'])
    base = {'name': repo['name'], 'path': repo['path'], 'vcs': kind or repo['vcs'], 'branch': repo.get('branch', ''),
            'host': repo['host']}
    if kind is None:
        if why == 'the folder does not exist':
            base.update(status=ERROR, guards=[('BLOCK', 'the folder does not exist')], steps=[], notes=[], changes=[],
                        current='', remote_state='?')
            return base
        steps = [{'kind': 'cd', 'cmd': cmdline(['cd', repo['path']], shell), 'why': ''},
                 {'kind': 'init', 'cmd': cmdline(['git', 'init', '-b', repo['base']], shell), 'why': 'only if this folder should be a git repository'},
                 {'kind': 'note', 'cmd': 'add a .gitignore (with the secret file names) and re-run publish_plan.py', 'why': ''}]
        base.update(status=NEEDS_INIT, guards=[('WARN', why)], steps=steps, notes=[], changes=[], current='', remote_state='?')
        return base
    try:
        if kind == 'git':
            result = plan_git(repo, inspect_git(repo, patterns, allowed), patterns, allowed, shell)
        else:
            result = plan_svn(repo, inspect_svn(repo, patterns, allowed), patterns, allowed, shell)
    except InspectError as exc:
        result = {'status': ERROR, 'guards': [('BLOCK', str(exc))], 'steps': [], 'notes': [], 'changes': [],
                  'current': '', 'remote_state': '?'}
    base['vcs'] = kind
    base.update(result)
    return base


def build_plan(config, shell='posix'):
    return [plan_repo(r, config['secret_patterns'], config['secret_allowed'], shell) for r in config['repositories']]


NEXT = {READY: 'run the commands', NOTHING: '-', BLOCKED: 'clear the BLOCK guards, re-run',
        NEEDS_INIT: 'init, re-run', ERROR: 'fix the path or the config'}


def render(config, plans, shell):
    out = ['PUBLISH PLAN%s - prepared only: nothing below was run; a person runs each command in order'
           % ((' for ' + config['front']) if config.get('front') else ''),
           'shell quoting: %s | gh on this machine: %s' % (shell, 'found' if shutil.which('gh') else 'not found')]
    for p in plans:
        out.append('')
        out.append('== %s (%s) [%s]' % (p['name'], p['vcs'], p['status']))
        out.append('   path: %s' % p['path'])
        if p['guards']:
            out.append('guards')
            for level, text in p['guards']:
                out.append('  %-5s %s' % (level, text))
        if p['changes']:
            out.append('changes')
            for code, path in p['changes']:
                out.append('  %-2s %s' % (code, path))
        for n in p['notes']:
            out.append('note: %s' % n)
        if p['steps']:
            out.append('commands')
            number, held = 0, False
            for s in p['steps']:
                if s['kind'] == 'note':
                    out.append('  -- %s' % s['cmd'])
                    held = p['status'] == BLOCKED
                    continue
                if s['kind'] in ('cd', 'url'):
                    out.append('     %s%s' % ('or open: ' if s['kind'] == 'url' else '', s['cmd']))
                    if s['why']:
                        out.append('     # %s' % s['why'])
                    continue
                number += 1
                tag = ' (waits for BLOCKED to clear)' if held else ''
                label = 'by hand: ' if s['kind'] == 'manual' else ''
                out.append('  %2d %s%s%s' % (number, label, s['cmd'], tag))
                if s['why']:
                    out.append('     # %s' % s['why'])
    out.append('')
    out.append('SUMMARY')
    rows = [('repository', 'vcs', 'status', 'branch', 'changes', 'remote', 'next')]
    for p in plans:
        branch = p['branch'] or '-'
        if p['vcs'] == 'git' and p.get('current') and p['current'] != p['branch']:
            branch += ' (on %s)' % p['current']
        rows.append((p['name'], p['vcs'] or '?', p['status'], branch if p['vcs'] != 'svn' else '-',
                     str(len(p['changes'])), p.get('remote_state', '?'), NEXT[p['status']]))
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for r in rows:
        out.append('  ' + '  '.join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
    counts = {}
    for p in plans:
        counts[p['status']] = counts.get(p['status'], 0) + 1
    out.append('TOTAL %d repositor%s: %s' % (len(plans), 'y' if len(plans) == 1 else 'ies',
                                             ', '.join('%d %s' % (counts[s], s) for s in (READY, NOTHING, BLOCKED, NEEDS_INIT, ERROR) if s in counts)))
    return '\n'.join(out) + '\n'


# ---------------------------------------------------------------- CLI

def inside(path, folder):
    try:
        return os.path.normcase(os.path.commonpath([os.path.abspath(path), os.path.abspath(folder)])) \
            == os.path.normcase(os.path.abspath(folder))
    except ValueError:  # another drive
        return False


def parse_args(argv):
    ap = argparse.ArgumentParser(description='Prepare (never run) the publish commands of a front across several repositories.')
    ap.add_argument('--config', required=True, help='the JSON config (see publish.example.json)')
    ap.add_argument('--out', help='also write the plan to this file (outside the kit and outside every planned repository)')
    ap.add_argument('--shell', choices=('posix', 'powershell'), default='posix', help='quoting of the prepared commands')
    return ap.parse_args(argv)


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass
    args = parse_args(argv)
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print('error: %s' % exc, file=sys.stderr)
        return 2
    if args.out:
        if inside(args.out, KIT_ROOT):
            print('error: --out %s is inside the kit; write case output elsewhere' % args.out, file=sys.stderr)
            return 2
        for r in config['repositories']:
            if inside(args.out, r['path']):
                print('error: --out %s is inside the planned repository %s; it would change its status' % (args.out, r['name']),
                      file=sys.stderr)
                return 2
    plans = build_plan(config, args.shell)
    text = render(config, plans, args.shell)
    sys.stdout.write(text)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
        print('written: %s' % args.out)
    return 0 if all(p['status'] in (READY, NOTHING) for p in plans) else 1


if __name__ == '__main__':
    sys.exit(main())
