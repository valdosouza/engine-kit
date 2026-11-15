"""Tests of publish_plan.py: throwaway git repositories (and an svn one when svn and
svnadmin are on PATH) under the system temporary folder, a config written next to them,
and the plan read back. The tool must prepare and never run: every test that plans a
repository can check that its status, index, refs and config are unchanged.

Run from the kit root: python -m unittest discover -s runtime/publish/tests -p "test_*.py"
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
if TOOL not in sys.path:
    sys.path.insert(0, TOOL)

import publish_plan as pp  # noqa: E402

SCRIPT = os.path.join(TOOL, 'publish_plan.py')
SKIP_SVN = 'svn and svnadmin are not on PATH: the svn plan is not exercised on this machine'
SETUP_ENV = {'GIT_CONFIG_NOSYSTEM': '1', 'GIT_TERMINAL_PROMPT': '0',
             'GIT_AUTHOR_NAME': 'ann', 'GIT_AUTHOR_EMAIL': 'ann@example.invalid',
             'GIT_COMMITTER_NAME': 'ann', 'GIT_COMMITTER_EMAIL': 'ann@example.invalid'}


def sh(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, env=dict(os.environ, **SETUP_ENV), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise AssertionError('%s failed: %s %s' % (' '.join(cmd), p.stdout.decode('utf-8', 'replace'),
                                                   p.stderr.decode('utf-8', 'replace')))
    return p.stdout.decode('utf-8', 'replace')


def write(path, body='x\n'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(body)


def run_cli(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = pp.main(argv)
    return code, buf.getvalue()


def snapshot(repo):
    """Everything a state-changing git command would move: status, index bytes, refs, config, HEAD."""
    def digest(*parts):
        p = os.path.join(repo, '.git', *parts)
        if not os.path.exists(p):
            return None
        with open(p, 'rb') as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    return {'status': sh(['git', '-C', repo, 'status', '--porcelain=v1', '--untracked-files=all']),
            'refs': sh(['git', '-C', repo, 'for-each-ref']),
            'index': digest('index'), 'config': digest('config'), 'head': digest('HEAD')}


class Scratch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-publish-')

    def tearDown(self):
        def retry(func, path, _):
            try:
                os.chmod(path, 0o700)  # git and svn keep read-only files
                func(path)
            except OSError:
                pass
        if sys.version_info >= (3, 12):
            shutil.rmtree(self.tmp, onexc=retry)
        else:
            shutil.rmtree(self.tmp, onerror=retry)

    def path(self, *parts):
        return os.path.join(self.tmp, *parts)

    def git_repo(self, name, files=None, branch='main'):
        """A repository with one commit holding `files` (default: README.md)."""
        repo = self.path(name)
        sh(['git', 'init', '-q', '-b', branch, repo])
        sh(['git', '-C', repo, 'config', 'core.autocrlf', 'false'])
        sh(['git', '-C', repo, 'config', 'commit.gpgsign', 'false'])
        for rel, body in (files or {'README.md': 'readme\n'}).items():
            write(os.path.join(repo, rel), body)
        sh(['git', '-C', repo, 'add', '-A'])
        sh(['git', '-C', repo, 'commit', '-q', '-m', 'start'])
        return repo

    def config(self, *repos, **top):
        data = dict(top)
        data['repositories'] = list(repos)
        cfg = self.path('cfg', 'publish.json')
        write(cfg, json.dumps(data, indent=1))
        return cfg

    def plan(self, *repos, shell='posix', **top):
        return pp.build_plan(pp.load_config(self.config(*repos, **top)), shell)

    @staticmethod
    def entry(repo, **kw):
        e = {'path': repo, 'branch': 'feature/refunds', 'message': 'feat: refunds', 'host': 'github',
             'remote_url': 'git@github.com:acme/%s.git' % os.path.basename(repo)}
        e.update(kw)
        return e

    @staticmethod
    def cmds(plan):
        return [s['cmd'] for s in plan['steps'] if s['kind'] != 'cd']

    @staticmethod
    def kinds(plan):
        return [s['kind'] for s in plan['steps']]


# ---------------------------------------------------------------- pure functions

class Pure(unittest.TestCase):
    def test_secret_names(self):
        allowed = pp.DEFAULT_ALLOWED
        for name in ('.env', '.env.local', 'app/.env.production', 'a\\b\\.env'):
            self.assertTrue(pp.is_secret(name, pp.DEFAULT_SECRETS, allowed), name)
        for name in ('.env.example', 'cfg/.env.example', 'env.txt', '.envrc', 'README.md'):
            self.assertFalse(pp.is_secret(name, pp.DEFAULT_SECRETS, allowed), name)

    def test_web_url_of_every_remote_form_and_no_credentials(self):
        for url in ('git@github.com:acme/orders.git', 'https://github.com/acme/orders.git',
                    'ssh://git@github.com/acme/orders.git', 'https://user:secret@github.com/acme/orders'):
            self.assertEqual(pp.web_url(url), 'https://github.com/acme/orders', url)
        self.assertIsNone(pp.web_url('/srv/git/orders.git'))
        self.assertEqual(pp.redact('https://user:secret@host.invalid/a.git'), 'https://host.invalid/a.git')

    def test_quoting_per_shell(self):
        self.assertEqual(pp.cmdline(['git', 'add', '--', 'src/a.py'], 'posix'), 'git add -- src/a.py')
        self.assertEqual(pp.quote("it's done", 'posix'), "'it'\"'\"'s done'")
        self.assertEqual(pp.quote("it's done", 'powershell'), "'it''s done'")
        self.assertEqual(pp.quote('$HOME `x`', 'powershell'), "'$HOME `x`'")

    def test_a_message_paragraph_per_m(self):
        self.assertEqual(pp.message_args('title\n\nbody line 1\nbody line 2\n'),
                         ['-m', 'title', '-m', 'body line 1\nbody line 2'])


class Config(Scratch):
    def test_errors_are_usage_errors(self):
        bad = [{}, {'repositories': []}, {'repositories': [{'path': 'x'}]},
               {'repositories': [{'path': 'x', 'message': 'm', 'host': 'gitlab'}]},
               {'repositories': [{'path': 'x', 'message': 'm'}, {'path': 'x', 'message': 'm'}]}]
        for data in bad:
            cfg = self.path('bad.json')
            write(cfg, json.dumps(data))
            code, text = run_cli(['--config', cfg])
            self.assertEqual(code, 2, (data, text))
        code, text = run_cli(['--config', self.path('missing.json')])
        self.assertEqual(code, 2)

    def test_defaults_apply_and_paths_are_relative_to_the_config(self):
        repo = self.git_repo('api')
        cfg = self.config({'path': '../api', 'message': 'm'}, defaults={'branch': 'feature/x', 'host': 'other'})
        r = pp.load_config(cfg)['repositories'][0]
        self.assertEqual((r['branch'], r['host'], r['base'], r['remote']), ('feature/x', 'other', 'main', 'origin'))
        self.assertEqual(os.path.normcase(r['path']), os.path.normcase(repo))

    def test_the_example_config_loads(self):
        cfg = pp.load_config(os.path.join(TOOL, 'publish.example.json'))
        self.assertEqual([r['host'] for r in cfg['repositories']], ['github', 'github', 'other', 'none'])


# ---------------------------------------------------------------- git plans

class GitPlans(Scratch):
    def ready_repo(self):
        """On main, a remote set, changes: one modified, one new, one deleted, one with a space."""
        repo = self.git_repo('api', {'README.md': 'r\n', 'src/a.py': 'a\n', 'old.txt': 'o\n'})
        sh(['git', '-C', repo, 'remote', 'add', 'origin', 'git@github.com:acme/api.git'])
        write(os.path.join(repo, 'src', 'a.py'), 'a2\n')
        write(os.path.join(repo, 'docs', 'new page.md'), 'n\n')
        os.remove(os.path.join(repo, 'old.txt'))
        return repo

    def test_a_clean_repository_gets_the_commands_in_order(self):
        repo = self.ready_repo()
        p = self.plan(self.entry(repo))[0]
        self.assertEqual(p['status'], pp.READY, p['guards'])
        self.assertFalse([g for g in p['guards'] if g[0] in ('BLOCK', 'WARN')], p['guards'])
        self.assertEqual(self.kinds(p), ['cd', 'switch', 'add', 'check', 'commit', 'push', 'pr', 'url'])
        cmds = self.cmds(p)
        self.assertEqual(cmds[0], 'git switch -c feature/refunds')
        self.assertEqual(cmds[2], 'git diff --cached --name-status')
        self.assertEqual(cmds[3], "git commit -m 'feat: refunds'")
        self.assertEqual(cmds[4], 'git push -u origin feature/refunds')
        self.assertTrue(cmds[5].startswith('gh pr create --base main --head feature/refunds'))
        self.assertEqual(cmds[6], 'https://github.com/acme/api/compare/main...feature/refunds?expand=1')

    def test_uncommitted_changes_are_listed_and_added_by_path(self):
        repo = self.ready_repo()
        p = self.plan(self.entry(repo))[0]
        self.assertEqual(sorted(path for _, path in p['changes']), ['docs/new page.md', 'old.txt', 'src/a.py'])
        add = [c for c in self.cmds(p) if c.startswith('git add')]
        self.assertEqual(len(add), 1)
        for path in ("'docs/new page.md'", 'old.txt', 'src/a.py'):
            self.assertIn(path, add[0])

    def test_never_add_everything(self):
        repo = self.ready_repo()
        many = {'f%02d.txt' % i: 'x\n' for i in range(23)}
        for rel in many:
            write(os.path.join(repo, rel))
        plans = self.plan(self.entry(repo), self.entry(repo, name='same-again', host='other'))
        for p in plans:
            for c in self.cmds(p):
                words = c.split()
                if words[:2] == ['git', 'add']:
                    self.assertEqual(words[2], '--', c)
                    self.assertFalse({'.', '-A', '--all', '-u', '*'} & set(words[3:]), c)
                if words[:2] == ['git', 'commit']:
                    self.assertFalse({'-a', '--all'} & set(words), c)
            self.assertEqual(len([c for c in self.cmds(p) if c.startswith('git add')]), 3)  # 26 paths, 10 per line

    def test_a_tracked_env_blocks_and_its_untrack_comes_first(self):
        repo = self.git_repo('api', {'README.md': 'r\n', '.env': 'KEY=1\n'})
        write(os.path.join(repo, 'README.md'), 'r2\n')
        p = self.plan(self.entry(repo))[0]
        self.assertEqual(p['status'], pp.BLOCKED)
        self.assertTrue(any(g[0] == 'BLOCK' and 'tracked: .env' in g[1] and 'rotate' in g[1] for g in p['guards']))
        self.assertEqual(self.kinds(p)[:3], ['cd', 'untrack', 'note'])
        self.assertEqual(self.cmds(p)[0], 'git rm --cached -- .env')
        self.assertNotIn('.env', [c for c in self.cmds(p) if c.startswith('git add')][0].split())
        code, text = run_cli(['--config', self.config(self.entry(repo))])
        self.assertEqual(code, 1)
        self.assertIn('[BLOCKED]', text)
        self.assertIn('(waits for BLOCKED to clear)', text)

    def test_a_staged_env_local_blocks(self):
        repo = self.git_repo('api')
        write(os.path.join(repo, 'config', '.env.local'), 'TOKEN=1\n')
        sh(['git', '-C', repo, 'add', 'config/.env.local'])
        p = self.plan(self.entry(repo))[0]
        self.assertEqual(p['status'], pp.BLOCKED)
        self.assertTrue(any(g[0] == 'BLOCK' and 'staged: config/.env.local' in g[1] for g in p['guards']))
        self.assertEqual(self.cmds(p)[0], 'git rm --cached -- config/.env.local')

    def test_env_example_is_allowed_and_a_loose_env_is_left_out(self):
        repo = self.git_repo('api', {'README.md': 'r\n', '.env.example': 'KEY=\n'})
        write(os.path.join(repo, '.env.example'), 'KEY=\nOTHER=\n')
        write(os.path.join(repo, '.env'), 'KEY=real\n')
        p = self.plan(self.entry(repo))[0]
        self.assertEqual(p['status'], pp.READY, p['guards'])
        add = [c for c in self.cmds(p) if c.startswith('git add')][0].split()
        self.assertIn('.env.example', add)
        self.assertNotIn('.env', add)
        self.assertTrue(any(g[0] == 'WARN' and 'not ignored: .env' in g[1] for g in p['guards']))

    def test_after_the_untrack_the_plan_clears_and_the_commit_removes_it(self):
        repo = self.git_repo('api', {'README.md': 'r\n', '.env': 'KEY=1\n'})
        sh(['git', '-C', repo, 'rm', '-q', '--cached', '--', '.env'])  # what the person ran
        p = self.plan(self.entry(repo, remote_url=None, host='none'))[0]
        self.assertEqual(p['status'], pp.READY, p['guards'])
        self.assertTrue(any(g[0] == 'INFO' and 'leaves the tree' in g[1] for g in p['guards']))
        self.assertIn('commit', self.kinds(p))

    def test_a_missing_remote_is_created_github_or_by_hand(self):
        repo = self.git_repo('api')
        write(os.path.join(repo, 'a.txt'))
        gh = self.plan(self.entry(repo, remote_url=None, github_repo='acme/api'))[0]
        self.assertEqual(gh['remote_state'], 'missing')
        self.assertIn('gh repo create acme/api --private --source . --remote origin', self.cmds(gh))
        self.assertLess(self.kinds(gh).index('remote'), self.kinds(gh).index('push'))
        other = self.plan(self.entry(repo, host='other', remote_url='https://git.example.invalid/acme/api.git'))[0]
        self.assertIn('create the repository on the host (private)', self.cmds(other))
        self.assertIn('git remote add origin https://git.example.invalid/acme/api.git', self.cmds(other))
        unknown = self.plan(self.entry(repo, remote_url=None))[0]
        self.assertTrue(any('<owner>/<name>' in c for c in self.cmds(unknown)))

    def test_github_other_and_none_hosts(self):
        repo = self.git_repo('api')
        sh(['git', '-C', repo, 'remote', 'add', 'origin', 'https://git.example.invalid/acme/api.git'])
        write(os.path.join(repo, 'a.txt'))
        other = self.plan(self.entry(repo, host='other', remote_url=None))[0]
        self.assertNotIn('pr', self.kinds(other))
        self.assertFalse(any(c.startswith('gh ') for c in self.cmds(other)))
        self.assertIn('open a pull/merge request from feature/refunds into main at https://git.example.invalid/acme/api',
                      self.cmds(other))
        none = self.plan(self.entry(repo, host='none'))[0]
        self.assertEqual(self.kinds(none), ['cd', 'switch', 'add', 'check', 'commit'])
        github = self.plan(self.entry(repo, remote_url=None))[0]
        self.assertIn('pr', self.kinds(github))

    def test_publishing_the_base_branch_itself_opens_no_pull_request(self):
        repo = self.git_repo('api')
        sh(['git', '-C', repo, 'remote', 'add', 'origin', 'https://github.com/acme/api.git'])
        write(os.path.join(repo, 'a.txt'))
        p = self.plan(self.entry(repo, branch='main', base='main', remote_url=None))[0]
        self.assertIn('push', self.kinds(p))
        self.assertNotIn('pr', self.kinds(p))
        self.assertNotIn('url', self.kinds(p))
        self.assertTrue(any('no pull request' in n for n in p['notes']))

    def test_wrong_branch_and_an_existing_front_branch(self):
        repo = self.git_repo('api')
        sh(['git', '-C', repo, 'switch', '-q', '-c', 'feature/refunds'])
        sh(['git', '-C', repo, 'switch', '-q', '-c', 'spike'])
        write(os.path.join(repo, 'a.txt'))
        p = self.plan(self.entry(repo, host='none'))[0]
        self.assertTrue(any(g[0] == 'WARN' and "on branch 'spike'" in g[1] for g in p['guards']))
        self.assertEqual(self.cmds(p)[0], 'git switch feature/refunds')

    def test_nothing_to_publish(self):
        repo = self.git_repo('api')
        p = self.plan(self.entry(repo))[0]
        self.assertEqual(p['status'], pp.NOTHING)
        self.assertEqual(p['steps'], [])

    def test_ahead_and_behind_from_the_remote_tracking_refs(self):
        bare = self.path('server.git')
        sh(['git', 'init', '-q', '--bare', '-b', 'main', bare])
        repo = self.git_repo('api')
        sh(['git', '-C', repo, 'remote', 'add', 'origin', bare])
        sh(['git', '-C', repo, 'push', '-q', 'origin', 'main'])
        other = self.path('other')
        sh(['git', 'clone', '-q', bare, other])
        write(os.path.join(other, 'b.txt'))
        sh(['git', '-C', other, 'add', 'b.txt'])
        sh(['git', '-C', other, '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', 'b'])
        sh(['git', '-C', other, 'push', '-q', 'origin', 'main'])
        sh(['git', '-C', repo, 'fetch', '-q', 'origin'])
        write(os.path.join(repo, 'a.txt'))
        p = self.plan(self.entry(repo, remote_url=None, branch='main'))[0]
        self.assertTrue(any(g[0] == 'WARN' and 'behind origin/main by 1' in g[1] for g in p['guards']), p['guards'])

    def test_a_folder_without_version_control_and_a_missing_folder(self):
        os.makedirs(self.path('plain'))
        plans = self.plan(self.entry(self.path('plain')), self.entry(self.path('gone')))
        self.assertEqual([p['status'] for p in plans], [pp.NEEDS_INIT, pp.ERROR])
        self.assertIn('git init -b main', self.cmds(plans[0]))
        self.assertFalse(os.path.exists(os.path.join(self.path('plain'), '.git')))

    def test_powershell_quoting(self):
        repo = self.git_repo('api')
        write(os.path.join(repo, "it's.txt"))
        p = self.plan(self.entry(repo, message="fix: don't round", host='none'), shell='powershell')[0]
        self.assertIn("git add -- 'it''s.txt'", self.cmds(p))
        self.assertIn("git commit -m 'fix: don''t round'", self.cmds(p))

    def test_the_tool_does_not_change_the_repository(self):
        repo = self.ready_repo()
        write(os.path.join(repo, '.env'), 'K=1\n')
        sh(['git', '-C', repo, 'add', '.env'])
        before = snapshot(repo)
        out = self.path('out', 'plan.txt')
        code, text = run_cli(['--config', self.config(self.entry(repo), self.entry(repo, name='api-other', host='other')),
                              '--out', out])
        self.assertEqual(code, 1, text)
        self.assertEqual(snapshot(repo), before)
        with open(out, encoding='utf-8') as fh:
            self.assertIn('SUMMARY', fh.read())

    def test_out_is_refused_inside_a_planned_repository_and_inside_the_kit(self):
        repo = self.ready_repo()
        cfg = self.config(self.entry(repo))
        code, text = run_cli(['--config', cfg, '--out', os.path.join(repo, 'plan.txt')])
        self.assertEqual(code, 2)
        self.assertIn('inside the planned repository', text)
        self.assertFalse(os.path.exists(os.path.join(repo, 'plan.txt')))
        inside = os.path.join(pp.KIT_ROOT, 'plan.txt')
        code, text = run_cli(['--config', cfg, '--out', inside])
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(inside))

    def test_it_runs_isolated_from_another_folder(self):
        repo = self.ready_repo()
        cfg = self.config(self.entry(repo))
        before = snapshot(repo)
        p = subprocess.run([sys.executable, '-I', SCRIPT, '--config', cfg], cwd=self.tmp,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        text = p.stdout.decode('utf-8', 'replace')
        self.assertEqual(p.returncode, 0, text + p.stderr.decode('utf-8', 'replace'))
        self.assertIn('prepared only: nothing below was run', text)
        self.assertIn('TOTAL 1 repository: 1 READY', text)
        self.assertEqual(snapshot(repo), before)
        self.assertTrue(all(ord(ch) < 128 for ch in text))


# ---------------------------------------------------------------- svn plans

def file_url(path):
    return 'file:///' + os.path.abspath(path).replace('\\', '/').lstrip('/')


@unittest.skipUnless(shutil.which('svn') and shutil.which('svnadmin'), SKIP_SVN)
class SvnPlans(Scratch):
    def setUp(self):
        super().setUp()
        server = self.path('server')
        sh(['svnadmin', 'create', server])
        self.wc = self.path('wc')
        sh(['svn', 'checkout', '-q', '--non-interactive', file_url(server), self.wc])
        write(os.path.join(self.wc, 'a.txt'), 'a\n')
        write(os.path.join(self.wc, 'gone.txt'), 'g\n')
        sh(['svn', 'add', '-q', '--non-interactive', os.path.join(self.wc, 'a.txt'), os.path.join(self.wc, 'gone.txt')])
        sh(['svn', 'commit', '-q', '--non-interactive', '-m', 'start', '--username', 'ann', self.wc])

    def svn_status(self):
        return sh(['svn', 'status', '-v', '--non-interactive', self.wc])

    def test_changes_are_added_and_committed_by_path(self):
        write(os.path.join(self.wc, 'a.txt'), 'a2\n')
        write(os.path.join(self.wc, 'new.txt'), 'n\n')
        os.remove(os.path.join(self.wc, 'gone.txt'))
        write(os.path.join(self.wc, '.env.example'), 'K=\n')
        before = self.svn_status()
        p = self.plan({'path': self.wc, 'message': 'feat: refunds\n\nmore', 'vcs': 'svn'})[0]
        self.assertEqual(p['status'], pp.READY, p['guards'])
        self.assertEqual(self.svn_status(), before)
        cmds = self.cmds(p)
        self.assertIn('svn add -- .env.example new.txt', cmds)
        self.assertIn('svn delete -- gone.txt', cmds)
        commit = [c for c in cmds if c.startswith('svn commit')][0]
        self.assertTrue(commit.startswith("svn commit -m 'feat: refunds' -- "), commit)
        for path in ('a.txt', 'new.txt', 'gone.txt', '.env.example'):
            self.assertIn(path, commit.split())
        self.assertTrue(any('cut to its first paragraph' in g[1] for g in p['guards']))

    def test_a_versioned_or_added_env_blocks(self):
        write(os.path.join(self.wc, '.env'), 'K=1\n')
        sh(['svn', 'add', '-q', '--non-interactive', os.path.join(self.wc, '.env')])
        p = self.plan({'path': self.wc, 'message': 'm'})[0]
        self.assertEqual(p['status'], pp.BLOCKED)
        self.assertEqual(self.cmds(p)[0], 'svn revert -- .env')
        sh(['svn', 'commit', '-q', '--non-interactive', '-m', 'oops', '--username', 'ann', self.wc])
        p = self.plan({'path': self.wc, 'message': 'm'})[0]
        self.assertEqual(p['status'], pp.BLOCKED)
        self.assertEqual(self.cmds(p)[0], 'svn delete --keep-local -- .env')


if __name__ == '__main__':
    unittest.main()
