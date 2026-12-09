"""Validate schedule and execute its actual guard without network or secrets."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import unittest

import yaml


class MarketWorkflowTest(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parents[2] / ".github/workflows/refresh-market.yml"
        self.workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)

    def test_schedule_dispatch_serialization_secret_and_command_order(self):
        w = self.workflow
        self.assertEqual(w["on"]["schedule"], [{"cron": "30 23 * * 1-5"}])
        self.assertIn("workflow_dispatch", w["on"])
        self.assertEqual(w["concurrency"], {"group": "refresh-market", "cancel-in-progress": "false"})
        job = w["jobs"]["refresh"]
        self.assertEqual(job["env"], {"DATABASE_URL": "${{ secrets.DATABASE_URL }}", "PLANWISE_DB": ""})
        self.assertEqual(job["defaults"]["run"]["working-directory"], "Backend")
        steps = job["steps"]
        self.assertEqual(steps[0]["name"], "Require PostgreSQL database")
        self.assertEqual(steps[0]["working-directory"], ".")
        self.assertEqual([s["run"] for s in steps[-2:]],
                         ["python -m pipeline.ingest", "python -m pipeline.rank"])
        self.assertFalse(any("continue-on-error" in s for s in steps))

    def test_actual_guard_rejects_missing_blank_and_non_postgres_without_echoing_url(self):
        command = shlex.split(self.workflow["jobs"]["refresh"]["steps"][0]["run"])
        self.assertEqual(command[:2], ["python", "-c"])
        for url in (None, "", "   ", "sqlite:///local.db", "postgresql://", "postgresql://has space",
                    "postgresql://user:example-password@host/db", "postgres://host/db"):
            with self.subTest(url_kind="valid" if url and url.endswith("/db") else "invalid"):
                env = dict(os.environ)
                env.pop("DATABASE_URL", None)
                if url is not None:
                    env["DATABASE_URL"] = url
                result = subprocess.run([sys.executable, *command[1:]], env=env,
                                        capture_output=True, text=True, timeout=10)
                valid = url is not None and url.endswith("/db")
                self.assertEqual(result.returncode == 0, valid)
                self.assertNotIn("example-password", result.stdout + result.stderr)
