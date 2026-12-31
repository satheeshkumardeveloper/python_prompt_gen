import csv
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("csv_to_mysql.py")


class CsvToMysqlTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.directory = Path(self.temp_dir.name)
        self.csv_path = self.directory / "input.csv"
        self.sql_path = self.directory / "input.sql"

    def run_converter(self, *args, category="Fashion"):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.csv_path), *args],
            input=category + "\n", capture_output=True, text=True,
        )

    def test_uses_entered_category_and_escapes_values(self):
        with self.csv_path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["id", "prompt(source.json)", "category"])
            writer.writerow(["1", "O'Brien\\path\nsnow ☃\0", "ignored"])
            writer.writerow([])
        result = self.run_converter(category="Women's fashion")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Category:", result.stdout)
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        connection.execute(
            "CREATE TABLE prompt_collection (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "prompt TEXT NOT NULL, category TEXT, "
            "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.executescript(self.sql_path.read_text(encoding="utf-8"))
        row = connection.execute(
            "SELECT id, prompt, category, created_at FROM prompt_collection"
        ).fetchone()
        self.assertEqual(row[:3], (1, "O'Brien\\path\nsnow ☃\0", "Women's fashion"))
        self.assertIsNotNone(row[3])

    def test_prompt_column_and_empty_category(self):
        self.csv_path.write_text("prompt\nhello\n", encoding="utf-8")
        result = self.run_converter(category="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("VALUES ('hello', '');", self.sql_path.read_text(encoding="utf-8"))

    def test_rejects_missing_or_ambiguous_prompt_columns(self):
        for header in ("category", "prompt,prompt(source.json)"):
            with self.subTest(header=header):
                self.csv_path.write_text(header + "\n", encoding="utf-8")
                result = self.run_converter()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("exactly one prompt", result.stderr)
                self.assertFalse(self.sql_path.exists())

    def test_rejects_bad_rows_without_leaving_partial_output(self):
        self.csv_path.write_text("prompt,category\nhello,world\ninvalid\n", encoding="utf-8")
        result = self.run_converter()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expected 2", result.stderr)
        self.assertFalse(self.sql_path.exists())

    def test_does_not_overwrite_existing_output(self):
        self.csv_path.write_text("prompt\nhello\n", encoding="utf-8")
        self.sql_path.write_text("existing", encoding="utf-8")
        result = self.run_converter()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.sql_path.read_text(encoding="utf-8"), "existing")


if __name__ == "__main__":
    unittest.main()
