"""Run from Backend/:  .venv/bin/python -m unittest tests.test_sec_filings -v   (no network)"""
import unittest

from pipeline import sec_filings as sf


def block(rows):
    keys = ["accessionNumber", "filingDate", "acceptanceDateTime", "form", "items", "primaryDocument"]
    return {k: [r[i] for r in rows] for i, k in enumerate(keys)}


RECENT = block([
    ("a3", "2026-11-02", "2026-11-02T21:30:23.000Z", "8-K", "2.02,9.01", "x3.htm"),
    ("a2", "2026-10-01", "2026-10-01T12:00:00.000Z", "10-Q", "", "x2.htm"),
    ("a1", "2025-06-10", "2025-06-10T13:00:00.000Z", "8-K/A", "5.02", "x1.htm"),
    ("a0", "2024-01-05", "2024-01-05T13:00:00.000Z", "8-K", "8.01", "x0.htm"),
])


class SecFilingsTests(unittest.TestCase):
    def test_only_8k_forms_since_the_start_date(self):
        rows = sf.rows_from_block(RECENT, "AAA", "0000000001", "2024-12-01")
        self.assertEqual([r[0] for r in rows], ["a3", "a1"])  # 10-Q and the 2024-01 filing are out
        self.assertEqual(rows[0], ("a3", "AAA", "0000000001", "8-K", "2026-11-02", "2026-11-02T21:30:23.000Z", "2.02,9.01", "x3.htm"))

    def test_older_files_are_read_only_when_the_recent_block_does_not_reach_back_far_enough(self):
        calls = []
        old = block([("o1", "2024-12-20", "2024-12-20T14:00:00.000Z", "8-K", "7.01", "o.htm"),
                     ("o0", "2024-06-01", "2024-06-01T14:00:00.000Z", "8-K", "7.01", "o0.htm")])

        def get_old(url):
            calls.append(url)
            return old

        short = {"cik": 5, "filings": {"recent": block([("a9", "2025-03-01", "2025-03-01T10:00:00.000Z", "8-K", "2.02", "z.htm")]),
                                       "files": [{"name": "CIK0000000005-submissions-001.json"}]}}
        rows = sf.rows_for_company(short, "BBB", "2024-12-01", get_old)
        self.assertEqual(sorted(r[0] for r in rows), ["a9", "o1"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(rows[0][2], "0000000005")  # the id is zero-padded to 10 digits
        deep = {"cik": 5, "filings": {"recent": RECENT, "files": [{"name": "never.json"}]}}
        sf.rows_for_company(deep, "BBB", "2024-12-01", get_old)
        self.assertEqual(len(calls), 1)  # the recent block already reaches before the start date: no extra request


if __name__ == "__main__":
    unittest.main()
