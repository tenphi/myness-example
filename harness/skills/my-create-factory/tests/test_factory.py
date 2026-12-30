import datetime as dt
import importlib.machinery
import importlib.util
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/factory'
loader = importlib.machinery.SourceFileLoader('factory_script', str(SCRIPT))
spec = importlib.util.spec_from_loader('factory_script', loader)
factory = importlib.util.module_from_spec(spec)
loader.exec_module(factory)

STAGES = [{'id': 'review', 'label': 'Being reviewed', 'by': 'factory', 'days': 1},
          {'id': 'ok', 'label': 'Waits for your OK', 'by': 'you'},
          {'id': 'author', 'label': 'Waits for the author', 'by': 'others', 'days': 5, 'unlisted': True}]


class FactoryTests(unittest.TestCase):
    """A review factory's folder, with a clock the tests can turn."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'state'
        self.root.mkdir()
        self.config()
        self.clock = dt.datetime(2026, 1, 10, 12, tzinfo=dt.timezone.utc)
        real, factory.now = factory.now, lambda: self.clock
        self.addCleanup(setattr, factory, 'now', real)

    def config(self, **more):
        (self.root / 'config.json').write_text(json.dumps({'stages': STAGES, 'slots': 2, **more}))

    def run_script(self, command, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            got = factory.main([command, str(self.root), *map(str, args)])
        self.assertEqual(got, code, err.getvalue())
        return err.getvalue() if code else out.getvalue()

    def board(self, *found, page=None):
        path = self.root.parent / 'found.json'
        path.write_text(json.dumps([{'id': i, 'title': f'Title {i}', 'updatedAt': at} for i, at in found]))
        return self.run_script('board', '--found', path, *(['--page', page] if page else []))

    def task(self, key):
        return json.loads((self.root / 'tasks' / f'{key}.json').read_text())

    def later(self, **delta):
        self.clock += dt.timedelta(**delta)

    def test_an_empty_factory_with_nothing_found_is_quiet(self):
        self.assertTrue(self.board().startswith('QUIET · 2 of 2 slots free'))

    def test_a_task_goes_from_new_to_done_and_comes_back_when_it_changes(self):
        found = ('acme/app#7', '2026-01-10T09:00:00Z')
        self.assertTrue(self.board(found).startswith('WORK: 1 new'))
        self.run_script('set', 'acme/app#7', 'stage=review', 'title=Fix the menu')
        self.assertTrue(self.board(found).startswith('QUIET · 1 of 2 slots free'))
        self.later(hours=1)
        self.run_script('set', 'acme/app#7', 'stage=ok', 'what=A draft waits for you')
        self.assertEqual(self.task('acme-app-7')['since'], '2026-01-10T13:00:00Z')
        self.run_script('close', 'acme/app#7', 'done', 'Reviewed')
        self.assertFalse((self.root / 'tasks/acme-app-7.json').exists())
        self.assertTrue(self.board(found).startswith('QUIET'))
        again = self.board(('acme/app#7', '2026-01-11T09:00:00Z'))
        self.assertTrue(again.startswith('WORK: 1 new'))
        self.assertIn('BACK', again)

    def test_a_skipped_task_needs_no_entry_first_and_stays_hidden_until_it_changes(self):
        self.run_script('close', '#1', 'skipped', 'A bot opened it', 'title=Bump lodash')
        self.assertTrue(self.board(('#1', '2026-01-01T00:00:00Z')).startswith('QUIET'))
        closed = json.loads((self.root / 'closed.json').read_text())['#1']
        self.assertEqual((closed['result'], closed['title']), ('skipped', 'Bump lodash'))

    def test_a_change_in_the_source_shows_until_the_next_look(self):
        self.run_script('set', '#1', 'stage=ok', 'title=T')
        changed = ('#1', '2026-01-10T12:30:00Z')
        self.assertTrue(self.board(changed).startswith('WORK: 1 changed'))
        self.later(hours=1)
        self.run_script('set', '#1')
        self.assertTrue(self.board(changed).startswith('QUIET'))
        self.assertEqual(self.task('1')['since'], '2026-01-10T12:00:00Z')

    def test_late_asks_for_one_look_and_a_task_that_waits_for_the_user_is_never_late(self):
        for task, stage in (('#1', 'review'), ('#2', 'ok'), ('#3', 'author')):
            self.run_script('set', task, f'stage={stage}', 'title=T')
        found = [(f'#{n}', '2026-01-01T00:00:00Z') for n in (1, 2, 3)]
        self.later(days=3)
        board = self.board(*found)
        self.assertTrue(board.startswith('WORK: 1 late'))
        self.assertIn('#1 · T · 3d LATE', board)
        self.run_script('set', '#1', 'note=the worker waits for CI')
        self.assertTrue(self.board(*found).startswith('QUIET'))
        self.later(days=3)
        self.assertTrue(self.board(*found).startswith('WORK: 2 late'))

    def test_gone_only_where_the_source_should_still_list_it(self):
        self.run_script('set', '#1', 'stage=review', 'title=T')
        self.run_script('set', '#2', 'stage=author', 'title=T')
        board = self.board()
        self.assertTrue(board.startswith('WORK: 1 gone'))
        self.assertIn('#1 · T · 0d GONE', board)
        self.assertTrue(self.run_script('board').startswith('QUIET'), 'without --found nothing can be gone')

    def test_slots_count_sessions_and_ready_is_work_only_with_a_free_one(self):
        self.run_script('set', '#1', 'stage=review', 'title=T', 'session=s1')
        self.run_script('set', '#2', 'stage=review', 'title=T', 'session=s1')
        self.run_script('set', '#3', 'stage=ready', 'title=T')
        self.assertTrue(self.run_script('board').startswith('WORK: 1 ready · 1 of 2 slots free'))
        self.run_script('set', '#4', 'stage=review', 'title=T')
        self.assertTrue(self.run_script('board').startswith('QUIET · 0 of 2 slots free'))

    def test_ready_and_new_keep_the_sources_order_after_what_the_user_put_first(self):
        for task in ('#1', '#2', '#3'):
            self.run_script('set', task, 'stage=ready', 'title=T')
        self.config(first=['#1', '#9'])
        found = [(f'#{n}', '2026-01-01T00:00:00Z') for n in (3, 8, 2, 9, 1)]
        ids = [line.split(' · ')[0].strip() for line in self.board(*found).splitlines() if line.startswith('  ')]
        self.assertEqual(ids, ['#1', '#3', '#2', '#9', '#8'])

    def test_paused_starts_nothing(self):
        (self.root / 'session.json').write_text('{"status": "paused"}')
        self.assertTrue(self.board(('#1', '2026-01-01T00:00:00Z')).startswith('PAUSED'))

    def test_the_page_gets_stages_tasks_and_what_was_closed(self):
        self.run_script('set', '#1', 'stage=review', 'title=T', 'what=Reads the diff', 'note=private words',
                        'links=[{"label": "PR", "url": "https://x"}]')
        self.run_script('close', '#0', 'done', 'Posted', 'title=Old')
        self.later(days=2)
        out = self.root.parent / 'page.json'
        self.board(('#1', '2026-01-01T00:00:00Z'), ('#5', '2026-01-01T00:00:00Z'), page=out)
        page = json.loads(out.read_text())
        self.assertEqual([stage['id'] for stage in page['stages']], ['new', 'ready', 'review', 'ok', 'author'])
        self.assertEqual([(task['id'], task['stage']) for task in page['tasks']], [('#1', 'review'), ('#5', 'new')])
        self.assertTrue(page['tasks'][0]['over'])
        self.assertEqual(page['tasks'][0]['links'][0]['label'], 'PR')
        self.assertNotIn('private words', out.read_text())
        self.assertEqual([(task['id'], task['why']) for task in page['closed']], [('#0', 'Posted')])

    def test_what_is_wrong_is_refused_and_changes_nothing(self):
        for args in (('set', '#1', 'stage=nope', 'title=T'), ('set', '#1', 'stage=review'), ('set', '#1', 'title'),
                     ('set', '#1', 'id=2', 'stage=review', 'title=T'), ('set', '///', 'stage=review', 'title=T')):
            self.run_script(*args, code=2)
        self.assertFalse((self.root / 'tasks').exists())
        self.run_script('set', 'a/1', 'stage=review', 'title=T')
        self.assertIn('would share the file', self.run_script('set', 'a#1', 'stage=review', 'title=T', code=2))
        self.config(stages=[{'id': 'x', 'by': 'robots'}])
        self.assertIn('needs "by"', self.run_script('board', code=2))
        self.config()
        self.assertIn('found.json', self.run_script('board', '--found', self.root / 'found.json', code=2))

    def test_a_field_can_be_removed_and_text_stays_text(self):
        self.run_script('set', '#1', 'stage=review', 'title=2026', 'extra=true', 'note=x')
        self.run_script('set', '#1', 'note=')
        task = self.task('1')
        self.assertEqual((task['title'], task['extra']), ('2026', True))
        self.assertNotIn('note', task)

    def test_the_stages_in_the_examples_are_valid(self):
        examples = (SCRIPT.parents[1] / 'references/examples.md').read_text()
        blocks = [json.loads(block.split('```')[0]) for block in examples.split('```json')[1:]]
        self.assertEqual(len(blocks), 3)
        for stages in blocks:
            self.config(stages=stages)
            self.assertTrue(self.run_script('board').startswith('QUIET'))
            for stage in stages:
                self.assertTrue(stage['by'] == 'you' or stage['days'], stage)

    def test_old_closed_tasks_are_forgotten(self):
        self.run_script('close', '#1', 'skipped', 'no')
        self.later(days=200)
        self.run_script('close', '#2', 'done', 'yes')
        self.assertEqual(list(json.loads((self.root / 'closed.json').read_text())), ['#2'])


if __name__ == '__main__':
    unittest.main()
