"""讓 CI 的 unittest 也跑到清單時間段與排序的 node 測試（tools/tests/daterange.test.mjs）。"""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DateRangeTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), '沒有 node')
    def test_node(self):
        run = subprocess.run(['node', '--test', 'tools/tests/daterange.test.mjs'], cwd=ROOT,
                             capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
    unittest.main()
