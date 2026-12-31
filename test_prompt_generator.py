import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent


class PromptGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.work_dir = Path(self.temp_dir.name)
        shutil.copy(PROJECT_DIR / "Prompt-3.0.py", self.work_dir)
        shutil.copy(PROJECT_DIR / "highlight-04.json", self.work_dir)

    def run_generator(self, *args):
        return subprocess.run(
            [sys.executable, "Prompt-3.0.py", *args],
            cwd=self.work_dir,
            capture_output=True,
            text=True,
        )

    def test_selected_file_works_without_default_file(self):
        result = self.run_generator("-p", "10", "-d", "highlight-04.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        csv_files = list(self.work_dir.glob("*.csv"))
        self.assertEqual(len(csv_files), 1)
        with csv_files[0].open(newline="", encoding="utf-8") as file:
            rows = list(csv.reader(file))
        self.assertEqual(rows[0], ["prompt(highlight-04.json)"])
        self.assertEqual(len(rows), 11)

    def test_missing_data_file_reports_error_and_help_still_works(self):
        result = self.run_generator()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot load highlight.json", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(self.run_generator("--help").returncode, 0)

    def test_default_file_still_works(self):
        shutil.copy(self.work_dir / "highlight-04.json", self.work_dir / "highlight.json")
        result = self.run_generator("-p", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        csv_file = next(self.work_dir.glob("*.csv"))
        with csv_file.open(newline="", encoding="utf-8") as file:
            self.assertEqual(next(csv.reader(file)), ["prompt(highlight.json)"])


if __name__ == "__main__":
    unittest.main()
