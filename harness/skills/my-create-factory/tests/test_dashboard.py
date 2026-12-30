from pathlib import Path
import shutil
import subprocess
import unittest

HERE = Path(__file__).resolve().parent


def playwright():
    """True where node finds Playwright, as in a Claude Code cloud session or CI. Else: npm install playwright-core."""
    probe = "try { require.resolve('playwright') } catch { require.resolve('playwright-core') }"
    return bool(shutil.which('node')) and subprocess.run(['node', '-e', probe], cwd=HERE, capture_output=True).returncode == 0


class DashboardTests(unittest.TestCase):
    @unittest.skipUnless(playwright(), 'needs node and Playwright')
    def test_the_page_in_a_browser(self):
        run = subprocess.run(['node', str(HERE / 'dashboard.cjs')], capture_output=True, text=True, timeout=180)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
    unittest.main()
