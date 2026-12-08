import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/sync.py'
spec = importlib.util.spec_from_file_location('harness_sync', SCRIPT)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

ENV = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
       'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t'}


def manifest(name='my', description='My harness', scripts=None, projects=None):
    return json.dumps({
        'name': name,
        'description': description,
        'extensions': {'dev.harnesspm': {
            'docs': './notes',
            'scripts': scripts or {'store': {'file': './dev.harnesspm/scripts/store.py'}},
            'projects': projects or {'github.com/your-name/example-app': './projects/example-app'},
        }},
    }, indent=2) + '\n'


WORKFLOW = '# How I work\n\n## Habits\n\n- Sample habit one.\n- Sample habit two.\n\n## Feedback\n\nFollow `my-improve`.\n'
HANDOFF = '---\nname: my-handoff\n---\n\n# Handoff\n\nSave a note in `my:store`; `my-takeover` reads it.\n'
AGENTS = '# Harness\n\n## Section A\n\nLine a.\n\n## Section B\n\nLine b.\n'


class SyncTests(unittest.TestCase):
    """A local repository plays the upstream starter; copies of it play users' harnesses."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.upstream = self.root / 'upstream'
        self.init(self.upstream)
        self.v1 = self.commit(self.upstream, {
            '.upstream.json': json.dumps({'url': str(self.upstream), 'branch': 'main', 'commit': None}) + '\n',
            'harness/plugin.json': manifest(),
            'harness/dev.harnesspm/rules/workflow.md': WORKFLOW,
            'harness/skills/my-handoff/SKILL.md': HANDOFF,
            'harness/notes/repos.md': '| example-app |\n',
            'harness/notes/old.md': 'old note\n',
            'harness/notes/tweaked.md': 'a note\n',
            'harness/projects/example-app/rules.md': 'example rules\n',
            'AGENTS.md': AGENTS,
            'README.md': '# Starter\n',
        }, 'starter')

    def git(self, repo, *args):
        return subprocess.run(['git', '-C', str(repo), *args], env=ENV, check=True, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()

    def init(self, repo):
        repo.mkdir()
        self.git(repo, 'init', '-q', '-b', 'main')

    def commit(self, repo, files, message, executable=()):
        for path, text in files.items():
            target = repo / path
            if text is None:
                target.unlink()
                while target.parent != repo and not any(target.parent.iterdir()):
                    target = target.parent
                    target.rmdir()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
        for path in executable:
            os.chmod(repo / path, 0o755)
        self.git(repo, 'add', '-A')
        self.git(repo, 'commit', '-qm', message)
        return self.git(repo, 'rev-parse', 'HEAD')

    def template_copy(self, changes=None):
        """GitHub's "Use this template": the upstream's files in a new history of one commit."""
        repo = self.root / f'copy{len(list(self.root.iterdir()))}'
        self.init(repo)
        files = {path: (self.upstream / path).read_text() for path in self.git(self.upstream, 'ls-files').splitlines()}
        self.commit(repo, {**files, **(changes or {})}, 'Initial commit')
        return repo

    def sync(self, repo, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args, '--harness', str(repo), '--upstream', str(self.upstream)],
                              env=ENV, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def plan(self, repo, *args):
        result = self.sync(repo, 'plan', '--json', *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        return data, {item['path']: item['action'] for item in data['items']}

    def read(self, repo, path):
        return (repo / path).read_text()

    def test_template_copy_takes_upstream_changes_and_keeps_its_own(self):
        mine = self.template_copy()
        my_manifest = manifest(description='Alex works like this', projects={'github.com/alex/app': './projects/app'})
        self.commit(mine, {
            'harness/dev.harnesspm/rules/workflow.md': WORKFLOW.replace('Sample habit one.', 'My own habit.'),
            'harness/notes/repos.md': '| app |\n',
            'harness/notes/tweaked.md': 'my note\n',
            'harness/projects/example-app/rules.md': None,
            'harness/projects/app/rules.md': 'app rules\n',
            'harness/plugin.json': my_manifest,
            'AGENTS.md': AGENTS.replace('Line a.', 'Line a, mine.'),
        }, 'make it mine')
        v2 = self.commit(self.upstream, {
            'harness/skills/my-sync-upstream/SKILL.md': '---\nname: my-sync-upstream\n---\n\nUses `my:store`.\n',
            'harness/skills/my-sync-upstream/scripts/sync.py': 'print(1)\n',
            'README.md': '# Starter\n\nNow with more.\n',
            'AGENTS.md': AGENTS.replace('Line b.', 'Line b, improved.'),
            'harness/dev.harnesspm/rules/workflow.md': WORKFLOW.replace('Sample habit one.', 'Sample habit one, reworded.'),
            'harness/notes/repos.md': '| example-app | more |\n',
            'harness/projects/example-app/rules.md': 'example rules v2\n',
            'harness/notes/old.md': None,
            'harness/notes/tweaked.md': None,
            'harness/plugin.json': manifest(description='The starter, better', scripts={
                'store': {'file': './dev.harnesspm/scripts/store.py'}, 'lint': {'file': './dev.harnesspm/scripts/lint.py'}}),
        }, 'v2', executable=['harness/skills/my-sync-upstream/scripts/sync.py'])

        data, actions = self.plan(mine)
        self.assertEqual(data['base'], {'commit': self.v1, 'how': 'the same files as your first commit'})
        self.assertEqual(actions, {
            'harness/skills/my-sync-upstream/SKILL.md': 'add',
            'harness/skills/my-sync-upstream/scripts/sync.py': 'add',
            'README.md': 'update',
            'AGENTS.md': 'merge',
            'harness/notes/old.md': 'delete',
            'harness/plugin.json': 'manifest',
            'harness/dev.harnesspm/rules/workflow.md': 'conflict',
            'harness/notes/tweaked.md': 'kept',
            'harness/notes/repos.md': 'skip',
            'harness/projects/example-app/rules.md': 'skip',
        })
        self.assertEqual(self.git(mine, 'status', '--porcelain'), '', 'plan changes no file')

        result = self.sync(mine, 'apply', '--commit', v2)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn('To decide', result.stdout)
        self.assertEqual(self.read(mine, 'README.md'), '# Starter\n\nNow with more.\n')
        self.assertEqual(self.read(mine, 'AGENTS.md'), AGENTS.replace('Line a.', 'Line a, mine.').replace('Line b.', 'Line b, improved.'))
        workflow = self.read(mine, 'harness/dev.harnesspm/rules/workflow.md')
        for text in ('<<<<<<< yours', '- My own habit.', '- Sample habit one, reworded.', '>>>>>>> upstream'):
            self.assertIn(text, workflow)
        self.assertFalse((mine / 'harness/notes/old.md').exists())
        self.assertEqual(self.read(mine, 'harness/notes/tweaked.md'), 'my note\n')
        self.assertEqual(self.read(mine, 'harness/notes/repos.md'), '| app |\n')
        self.assertFalse((mine / 'harness/projects/example-app').exists())
        self.assertTrue(os.access(mine / 'harness/skills/my-sync-upstream/scripts/sync.py', os.X_OK))
        plugin = json.loads(self.read(mine, 'harness/plugin.json'))
        self.assertEqual(plugin['description'], 'Alex works like this')
        self.assertEqual(plugin['extensions']['dev.harnesspm']['projects'], {'github.com/alex/app': './projects/app'})
        self.assertEqual(sorted(plugin['extensions']['dev.harnesspm']['scripts']), ['lint', 'store'])
        self.assertEqual(json.loads(self.read(mine, '.upstream.json'))['commit'], v2)

        self.commit(mine, {'harness/dev.harnesspm/rules/workflow.md': WORKFLOW.replace('Sample habit one.', 'My own habit.'),
                           'harness/notes/tweaked.md': None}, 'sync')
        data, actions = self.plan(mine)
        self.assertEqual(data['base'], {'commit': v2, 'how': 'the last sync, recorded in .upstream.json'})
        self.assertEqual(actions, {})
        self.assertIn('Up to date', self.sync(mine, 'plan').stdout)

        self.commit(self.upstream, {'README.md': '# Starter\n\nEven more.\n'}, 'v3')
        self.assertEqual(self.plan(mine)[1], {'README.md': 'update'})

    def test_renamed_harness_gets_upstream_paths_and_ids_mapped(self):
        def alex(text):
            return text.replace('my-', 'alex-').replace('my:', 'alex:')
        mine = self.template_copy()
        self.commit(mine, {'harness/skills/my-handoff/SKILL.md': None,
                           'harness/skills/alex-handoff/SKILL.md': alex(HANDOFF),
                           'harness/plugin.json': manifest(name='alex')}, 'rename to alex')
        takeover = '---\nname: my-takeover\n---\n\nRead what `my-handoff` saved in `my:store`. Name skills `my-<name>`.\n'
        test = "FIXTURE = {'harness/skills/my-takeover/SKILL.md': 'Uses `my:store`.'}\n"
        self.commit(self.upstream, {'harness/skills/my-takeover/SKILL.md': takeover,
                                    'harness/skills/my-takeover/tests/test_takeover.py': test,
                                    'harness/skills/my-handoff/SKILL.md': HANDOFF + 'One more line.\n'}, 'v2')

        data, actions = self.plan(mine)
        self.assertEqual(data['names'], {'upstream': 'my', 'yours': 'alex'})
        self.assertEqual(actions, {'harness/skills/alex-takeover/SKILL.md': 'add',
                                   'harness/skills/alex-takeover/tests/test_takeover.py': 'add',
                                   'harness/skills/alex-handoff/SKILL.md': 'update'})
        self.assertEqual(self.sync(mine, 'apply').returncode, 0)
        self.assertEqual(self.read(mine, 'harness/skills/alex-takeover/SKILL.md'), alex(takeover))
        self.assertEqual(self.read(mine, 'harness/skills/alex-takeover/tests/test_takeover.py'), test, 'test data keeps its names')
        self.assertEqual(self.read(mine, 'harness/skills/alex-handoff/SKILL.md'), alex(HANDOFF) + 'One more line.\n')
        self.assertFalse((mine / 'harness/skills/my-takeover').exists())

    def test_a_clone_uses_the_merge_base_and_a_removed_skill_stays_removed(self):
        mine = self.root / 'clone'
        subprocess.run(['git', 'clone', '-q', str(self.upstream), str(mine)], env=ENV, check=True)
        self.commit(mine, {'harness/skills/my-handoff/SKILL.md': None}, 'I do not hand off')
        self.commit(self.upstream, {'harness/skills/my-handoff/SKILL.md': HANDOFF + 'More.\n',
                                    'harness/skills/my-handoff/references/more.md': 'more\n'}, 'v2')
        data, actions = self.plan(mine)
        self.assertEqual(data['base'], {'commit': self.v1, 'how': 'the merge base of your history and the upstream'})
        self.assertEqual(actions, {'harness/skills/my-handoff/SKILL.md': 'missing',
                                   'harness/skills/my-handoff/references/more.md': 'missing'})
        self.assertTrue(all(item['reason'] == 'you removed the my-handoff skill' for item in data['items']))

    def test_skip_leaves_a_new_skill_out_and_later_syncs_respect_it(self):
        mine = self.template_copy()
        self.commit(self.upstream, {'harness/skills/my-extra/SKILL.md': 'extra\n',
                                    'harness/skills/my-extra/references/x.md': 'x\n',
                                    'README.md': '# Starter v2\n'}, 'v2')
        result = self.sync(mine, 'apply', '--skip', 'harness/skills/my-extra/')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((mine / 'harness/skills/my-extra').exists())
        self.assertEqual(self.read(mine, 'README.md'), '# Starter v2\n')
        self.git(mine, 'add', '-A')
        self.git(mine, 'commit', '-qm', 'sync')
        self.commit(self.upstream, {'harness/skills/my-extra/SKILL.md': 'extra v2\n'}, 'v3')
        self.assertEqual(self.plan(mine)[1], {'harness/skills/my-extra/SKILL.md': 'missing'})

    def test_a_copy_without_the_marker_gets_one_from_apply(self):
        mine = self.template_copy()
        self.commit(mine, {'.upstream.json': None}, 'copied before the marker existed')
        v2 = self.commit(self.upstream, {'README.md': '# Starter v2\n'}, 'v2')
        self.assertEqual(self.plan(mine)[1], {'README.md': 'update'})
        self.assertEqual(self.sync(mine, 'apply').returncode, 0)
        self.assertEqual(json.loads(self.read(mine, '.upstream.json')),
                         {'url': str(self.upstream), 'branch': 'main', 'commit': v2})

    def test_own_and_paths_in_the_marker_keep_files_yours_or_elsewhere(self):
        mine = self.template_copy()
        marker = {'url': str(self.upstream), 'branch': 'main', 'commit': self.v1,
                  'own': ['README.md'], 'paths': {'harness/skills/my-handoff/': 'bootstrap/handoff/'}}
        self.commit(mine, {'harness/skills/my-handoff/SKILL.md': None,
                           'bootstrap/handoff/SKILL.md': HANDOFF.replace('# Handoff', '# My handoff'),
                           '.upstream.json': json.dumps(marker) + '\n'}, 'my own README; the handoff skill lives elsewhere')
        v2 = self.commit(self.upstream, {'README.md': '# Starter v2\n', 'harness/skills/my-handoff/SKILL.md': HANDOFF + 'More.\n'}, 'v2')
        data, actions = self.plan(mine)
        self.assertEqual(actions, {'bootstrap/handoff/SKILL.md': 'merge', 'README.md': 'skip'})
        self.assertEqual([item['upstream_path'] for item in data['items']], ['harness/skills/my-handoff/SKILL.md', 'README.md'])
        self.assertEqual(self.sync(mine, 'apply').returncode, 0)
        self.assertEqual(self.read(mine, 'bootstrap/handoff/SKILL.md'), HANDOFF.replace('# Handoff', '# My handoff') + 'More.\n')
        self.assertEqual(self.read(mine, 'README.md'), '# Starter\n')
        self.assertEqual(json.loads(self.read(mine, '.upstream.json')), {**marker, 'commit': v2})

    def test_a_bad_marker_is_refused(self):
        mine = self.template_copy()
        self.commit(mine, {'.upstream.json': json.dumps({'url': str(self.upstream), 'own': 'README.md'})}, 'bad')
        result = self.sync(mine, 'plan')
        self.assertEqual(result.returncode, 1)
        self.assertIn('`own` must be a list', result.stderr)

    def test_apply_refuses_uncommitted_changes(self):
        mine = self.template_copy()
        (mine / 'README.md').write_text('dirty\n')
        result = self.sync(mine, 'apply')
        self.assertEqual(result.returncode, 1)
        self.assertIn('uncommitted changes', result.stderr)

    def test_a_copy_that_was_changed_before_its_first_commit_takes_the_nearest_base(self):
        mine = self.template_copy({'README.md': '# Mine\n'})
        self.commit(self.upstream, {'AGENTS.md': AGENTS + 'More.\n'}, 'v2')
        data, actions = self.plan(mine)
        self.assertEqual(data['base'], {'commit': self.v1, 'how': 'nearest to your first commit: 1 files differ'})
        self.assertEqual(actions, {'AGENTS.md': 'update'})

    def test_the_upstream_itself_is_up_to_date(self):
        self.assertEqual(self.plan(self.upstream)[1], {})

    def test_manifest_merges_key_by_key_and_keeps_your_own_keys(self):
        base = {'name': 'my', 'description': 'd', 'extensions': {'dev.harnesspm': {
            'scripts': {'a': {'file': 'a'}, 'b': {'file': 'b'}}, 'projects': {'x': 'y'}}}}
        yours = {'name': 'alex', 'description': 'mine', 'extensions': {'dev.harnesspm': {
            'scripts': {'a': {'file': 'a2'}, 'b': {'file': 'b'}, 'mine': {'file': 'm'}}, 'projects': {'me': 'p'}}}}
        theirs = {'name': 'my', 'description': 'd2', 'extensions': {'dev.harnesspm': {
            'scripts': {'a': {'file': 'a3'}, 'c': {'file': 'c'}}, 'projects': {'x': 'z'}}}}
        merged, conflicts = sync.merge_json(base, yours, theirs)
        self.assertEqual(merged, {'name': 'alex', 'description': 'mine', 'extensions': {'dev.harnesspm': {
            'scripts': {'a': {'file': 'a2'}, 'mine': {'file': 'm'}, 'c': {'file': 'c'}}, 'projects': {'me': 'p'}}}})
        self.assertEqual(conflicts, ['extensions/dev.harnesspm/scripts/a/file'])
        self.assertEqual(sync.key_changes(yours, merged), ['removes scripts/b', 'adds scripts/c'])

    def test_names_map_only_ids_and_known_skills(self):
        names = sync.Names('my', 'alex', {'my-handoff', 'my-new'}, {'alex-handoff'})
        self.assertEqual(names.path('harness/skills/my-new/SKILL.md'), 'harness/skills/alex-new/SKILL.md')
        self.assertEqual(names.path('harness/notes/my-notes.md'), 'harness/notes/my-notes.md')
        text = b'`my:store`, `my:<name>`, `my-handoff`, `my-new`, `my-<name>`, my-handoffs, in my harness: my-other'
        self.assertEqual(names.text(text),
                         b'`alex:store`, `alex:<name>`, `alex-handoff`, `alex-new`, `alex-<name>`, my-handoffs, in my harness: my-other')
        self.assertEqual(sync.Names('my', 'my', {'my-a'}, {'my-a'}).text(b'my:store'), b'my:store')


if __name__ == '__main__':
    unittest.main()
