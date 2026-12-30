import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

SCRIPT = Path(__file__).resolve().parents[1] / 'harness/dev.harnesspm/scripts/store.py'
spec = importlib.util.spec_from_file_location('harness_store', SCRIPT)
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)

SESSION_VARS = ('CLAUDE_CODE_REMOTE_SESSION_ID', 'CLAUDE_CODE_SESSION_ID', 'CODEX_SESSION_ID')


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


class StoreTests(unittest.TestCase):
    """Shallow clones of one bare remote play machines; a session id plays a session."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.remote = self.root / 'remote.git'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(self.remote)], check=True)
        seed = self.root / 'seed'
        subprocess.run(['git', 'clone', '-q', str(self.remote), str(seed)], check=True, stderr=subprocess.DEVNULL)
        (seed / 'README.md').write_text('harness\n')
        git(seed, 'add', '-A')
        git(seed, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'main')
        git(seed, 'push', '-q', 'origin', 'HEAD:main')
        self.machines = {}
        for name in ('a', 'b'):
            clone = self.root / f'harness-{name}'
            subprocess.run(['git', 'clone', '-q', '--depth', '1', f'file://{self.remote}', str(clone)],
                           check=True, stderr=subprocess.DEVNULL)
            git(clone, 'config', 'user.name', name)
            git(clone, 'config', 'user.email', f'{name}@t')
            self.machines[name] = {'STORE_REPO': str(clone), 'STORE_STATE_DIR': str(self.root / f'wt-{name}'),
                                   'STORE_TOKEN_DIR': str(self.root / f'tokens-{name}')}

    def run_store(self, machine, *args, stdin=None, session=None, **extra):
        env = {**os.environ, **self.machines[machine], **extra}
        for key in SESSION_VARS:
            env.pop(key, None)
        if session:
            env['CLAUDE_CODE_SESSION_ID'] = session
        return subprocess.run([sys.executable, str(SCRIPT), *args], env=env, input=stdin,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def ok(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_put_get_ls_rm_across_machines(self):
        self.ok(self.run_store('a', 'put', 'perf', 'runs/2026-11-26.json', stdin='{"p95": 120}'))
        self.ok(self.run_store('a', 'put', 'perf', 'notes.txt', stdin='hello'))
        self.assertEqual(json.loads(self.ok(self.run_store('b', 'get', 'perf', 'runs/2026-11-26.json'))), {'p95': 120})
        self.assertEqual(self.ok(self.run_store('b', 'ls', 'perf')).split(), ['notes.txt', 'runs/2026-11-26.json'])
        self.assertEqual(self.ok(self.run_store('b', 'ls', 'perf', 'runs/')).split(), ['runs/2026-11-26.json'])
        self.ok(self.run_store('b', 'rm', 'perf', 'notes.txt'))
        self.assertEqual(self.run_store('a', 'get', 'perf', 'notes.txt').returncode, 1)
        self.assertIn('README.md', git(self.remote, 'ls-tree', '--name-only', 'state'))

    def test_values_are_checked(self):
        bad = self.run_store('a', 'put', 'perf', 'x.json', stdin='{not json')
        self.assertEqual(bad.returncode, 2)
        self.assertIn('not valid JSON', bad.stderr)
        big = self.run_store('a', 'put', 'perf', 'big.txt', stdin='x' * 50, STORE_MAX_BYTES='10')
        self.assertEqual(big.returncode, 2)
        self.assertEqual(self.run_store('a', 'put', 'perf', '../escape', stdin='x').returncode, 2)
        self.assertEqual(self.run_store('a', 'put', 'Bad NS', 'k', stdin='x').returncode, 2)

    def test_history_and_diff_compare_runs(self):
        for p95 in (120, 135, 110):
            self.ok(self.run_store('a', 'put', 'perf', 'latest.json', stdin=json.dumps({'p95': p95, 'route': 'home'})))
        history = self.ok(self.run_store('b', 'history', 'perf', 'latest.json')).strip().splitlines()
        self.assertEqual(len(history), 3)
        self.assertEqual(json.loads(self.ok(self.run_store('b', 'get', 'perf', 'latest.json', '--at', '1')))['p95'], 135)
        self.assertEqual(json.loads(self.ok(self.run_store('b', 'get', 'perf', 'latest.json', '--at', '2')))['p95'], 120)
        diff = self.ok(self.run_store('b', 'diff', 'perf', 'latest.json'))
        self.assertIn('-  "p95": 135', diff)
        self.assertIn('+  "p95": 110', diff)
        self.assertNotIn('route', [line[1:].strip() for line in diff.splitlines() if line[:1] in '+-' and 'route' in line])
        self.assertEqual(self.run_store('b', 'get', 'perf', 'latest.json', '--at', '5').returncode, 1)

    def test_a_rejected_push_replays_only_its_own_keys(self):
        b = store.Store(self.machines['b']['STORE_REPO'], self.machines['b']['STORE_STATE_DIR'],
                        self.machines['b']['STORE_TOKEN_DIR'])
        self.ok(self.run_store('a', 'put', 'perf', 'one.txt', stdin='1'))
        b.sync()
        self.ok(self.run_store('a', 'put', 'perf', 'two.txt', stdin='2'))
        self.assertEqual(b._attempt('perf', {'three.txt': b'3'}, 'stale write'), 'rejected')
        self.assertTrue(b.put('perf', 'three.txt', b'3'))
        self.assertEqual(self.ok(self.run_store('a', 'ls', 'perf')).split(), ['one.txt', 'three.txt', 'two.txt'])

    def test_lock_keeps_other_sessions_out_even_on_one_machine(self):
        self.ok(self.run_store('a', 'lock', 'queue', session='s1'))
        self.assertEqual(self.run_store('a', 'put', 'queue', 'k', stdin='x', session='s2').returncode, 75)
        self.assertEqual(self.run_store('b', 'lock', 'queue').returncode, 75)
        self.ok(self.run_store('a', 'put', 'queue', 'k', stdin='x', session='s1'))
        self.ok(self.run_store('a', 'put', 'other', 'k', stdin='x', session='s2'))
        self.assertIn('released', self.ok(self.run_store('a', 'unlock', 'queue', session='s1')))
        self.ok(self.run_store('b', 'lock', 'queue'))

    def test_a_session_keeps_and_renews_its_lock_after_its_container_was_replaced(self):
        # A long-running session's new container has no token file, only the same session id.
        self.ok(self.run_store('a', 'lock', 'queue', '--hours', '1', session='s1'))
        self.ok(self.run_store('b', 'put', 'queue', 'k', stdin='x', session='s1'))
        before = json.loads(git(self.remote, 'show', 'state:queue/.lock.json'))['expiresAt']
        self.ok(self.run_store('b', 'lock', 'queue', '--hours', '30', session='s1'))
        self.assertGreater(json.loads(git(self.remote, 'show', 'state:queue/.lock.json'))['expiresAt'], before)
        self.assertIn('released', self.ok(self.run_store('b', 'unlock', 'queue', session='s1')))

    def test_a_stolen_lock_shuts_out_the_session_that_held_it(self):
        self.ok(self.run_store('a', 'lock', 'queue', session='s1'))
        self.assertEqual(self.run_store('b', 'lock', 'queue', session='s2').returncode, 75)
        self.ok(self.run_store('b', 'lock', 'queue', '--steal', session='s2'))
        self.assertEqual(self.run_store('a', 'put', 'queue', 'k', stdin='x', session='s1').returncode, 75)
        self.assertEqual(self.run_store('a', 'lock', 'queue', session='s1').returncode, 75)

    def test_push_refuses_a_folder_that_was_not_pulled(self):
        self.ok(self.run_store('a', 'put', 'queue', 'config.json', stdin='{}'))
        fresh = self.root / 'fresh'
        for prepare in (lambda: None, fresh.mkdir, lambda: (fresh / 'one.json').write_text('{}')):
            prepare()
            self.assertNotEqual(self.run_store('a', 'push', 'queue', str(fresh)).returncode, 0)
        self.assertIn('config.json', self.ok(self.run_store('a', 'ls', 'queue')))

    def test_an_expired_lock_can_be_taken(self):
        self.ok(self.run_store('a', 'lock', 'queue', '--hours', '-1'))
        self.ok(self.run_store('b', 'lock', 'queue'))
        self.assertIn('queue: 0 keys, lock: ', self.ok(self.run_store('a', 'status', 'queue')))

    def test_pull_and_push_mirror_a_folder_in_one_commit(self):
        src = self.root / 'src'
        (src / 'runs').mkdir(parents=True)
        (src / 'a.json').write_text('{"a": 1}')
        (src / 'runs/1.json').write_text('{"r": 1}')
        (src / '.hidden').write_text('skip')
        self.ok(self.run_store('a', 'push', 'perf', str(src), '-m', 'seed'))
        (src / 'a.json').unlink()
        (src / 'runs/2.json').write_text('{"r": 2}')
        self.ok(self.run_store('a', 'push', 'perf', str(src), '-m', 'second'))
        changed = git(self.remote, 'show', '--name-status', '--format=', 'state').split()
        self.assertEqual(changed, ['D', 'perf/a.json', 'A', 'perf/runs/2.json'])
        out = self.root / 'out'
        self.ok(self.run_store('b', 'pull', 'perf', str(out)))
        self.assertEqual(sorted(p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()),
                         ['.store', 'runs/1.json', 'runs/2.json'])
        (self.root / 'busy').mkdir()
        (self.root / 'busy/mine.txt').write_text('keep')
        self.assertEqual(self.run_store('b', 'pull', 'perf', str(self.root / 'busy')).returncode, 2)
        self.assertTrue((self.root / 'busy/mine.txt').exists())

    def test_default_folders_follow_the_harness_name_and_plugin_data(self):
        repo = Path(self.machines['a']['STORE_REPO'])
        clean = {k: v for k, v in os.environ.items()
                 if k not in ('PLUGIN_DATA', 'STORE_STATE_DIR', 'STORE_TOKEN_DIR')}
        with unittest.mock.patch.dict(os.environ, clean, clear=True):
            os.environ['HOME'] = str(self.root / 'home')
            self.assertEqual(store.Store(repo).wt, self.root / 'home/.harnesspm/data/harness-a/store/state')
            (repo / 'harness').mkdir()
            (repo / 'harness/plugin.json').write_text('{"name": "alex"}')
            self.assertEqual(store.Store(repo).tokens, self.root / 'home/.harnesspm/data/alex/store/tokens')
            os.environ['PLUGIN_DATA'] = str(self.root / 'data')
            self.assertEqual(store.Store(repo).wt, self.root / 'data/store/state')

    def test_push_with_release_needs_the_lock(self):
        src = self.root / 'src'
        src.mkdir()
        (src / 'k.txt').write_text('v')
        refused = self.run_store('a', 'push', 'queue', str(src), '--release')
        self.assertEqual(refused.returncode, 2)
        self.ok(self.run_store('a', 'lock', 'queue'))
        self.ok(self.run_store('a', 'push', 'queue', str(src), '--release'))
        self.assertNotIn('.lock.json', git(self.remote, 'ls-tree', '-r', '--name-only', 'state'))


if __name__ == '__main__':
    unittest.main()
