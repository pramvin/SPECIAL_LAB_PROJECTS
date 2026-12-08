"""Run from Backend/ with the GEPA source on the path:
    GEPA_SRC=/path/to/gepa-main/src .venv/bin/python -m unittest tests.test_gepa_learn -v
No network and no model: the task model and the reflection model are fakes. Skipped when `gepa` is not importable.
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

if os.environ.get("GEPA_SRC"):
    sys.path.insert(0, os.environ["GEPA_SRC"])
try:
    import gepa  # noqa: F401
except ImportError:
    gepa = None

from experiments.gepa import cases as gc
from experiments.gepa import learn as ln
from experiments.gepa import run as rn
from tests.test_gepa_cases import filings_of, synthetic  # noqa: F401
from tests.test_gepa_run import Scripted

GOOD = json.dumps({"p": 0.6, "reason": "because"})


def write_db(folder, prices) -> str:
    db = os.path.join(folder, "x.db")
    conn = sqlite3.connect(db)
    long = pd.concat({k: getattr(prices, k).stack() for k in ("open", "high", "low", "close", "volume")}, axis=1)
    long.index.names = ["date", "ticker"]
    long.reset_index().to_sql("prices", conn, index=False)
    conn.close()
    return db


class PureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = gc.build_cases(synthetic(), per_week={"train": 3, "val": 3, "test": 3})
        cls.case = cls.cases[0]

    def test_the_first_prompt_is_exactly_the_old_one_and_lessons_are_appended(self):
        self.assertEqual(ln.build_system("P", ln.SEED_LESSONS), rn.TASKS["P"]["system"])
        self.assertEqual(ln.build_system("P", "  "), rn.TASKS["P"]["system"])
        text = ln.build_system("P", "Rule 1: x")
        self.assertTrue(text.startswith(rn.TASKS["P"]["system"]))
        self.assertTrue(text.endswith("Rule 1: x"))
        self.assertIn("Lessons learned", text)

    def test_brief_drops_the_price_list_but_keeps_the_tools(self):
        short = ln.brief(self.case.text)
        self.assertNotIn("day -29:", short)
        self.assertIn("Tool 2", short)
        self.assertIn("Tool 4", short)
        self.assertLess(len(short), len(self.case.text))
        self.assertEqual(ln.brief("no prices here"), "no prices here")

    def test_feedback_states_the_real_outcome_the_score_and_the_flat_answer(self):
        ok = {"valid": True, "error": None}
        for task, label in (("P", "label_big"), ("D", "label_beat")):
            for value in (0, 1):
                case = gc.Case(**{**self.case.__dict__, label: value})
                text = ln.feedback(task, case, ok, 0.30, 0.51)
                self.assertIn("YES" if value else "NO", text.split(",")[0])
                self.assertIn("0.30", text)
                self.assertIn("0.51", text)
                self.assertIn(f"{rn.TASKS[task]['base_rate']}", text)
        bad = ln.feedback("P", self.case, {"valid": False, "error": "not JSON"}, 0.2, 0.9)
        self.assertIn("unusable", bad)

    def test_pick_sets_balance_the_train_set_but_not_the_val_or_test_set(self):
        train, val, test = ln.pick_sets(self.cases, "P", 0, 10, 10, balance=True)
        share = sum(c.label_big for c in train) / len(train)
        self.assertAlmostEqual(share, 0.5, delta=0.01)
        self.assertTrue(all(c.split == "train" for c in train) and all(c.split == "val" for c in val))
        self.assertTrue(all(c.split == "test" and c.in_p_test for c in test))
        natural = ln.pick_sets(self.cases, "P", 0, 10, 10, balance=False)[0]
        self.assertLess(sum(c.label_big for c in natural) / len(natural), 0.35)

    def test_test_only_scores_the_given_text_without_learning(self):
        prices = synthetic()
        with tempfile.TemporaryDirectory() as tmp:
            db = write_db(tmp, prices)
            skill, out = os.path.join(tmp, "skill.txt"), os.path.join(tmp, "run")
            with open(skill, "w") as fh:
                fh.write("Trend up: answer 0.55.\n")
            with mock.patch.object(ln, "learn", side_effect=AssertionError("must not learn")):
                ln.main(["--fake", "--task", "D", "--test-only", "--seed-file", skill, "--no-a0", "--test-n", "20",
                         "--db", db, "--out", out])
            summary = json.load(open(os.path.join(out, "summary.json")))
            self.assertTrue(summary["test_only"])
            self.assertEqual(summary["test"]["n"], 20)
            self.assertNotIn("A0", summary["test"])
            self.assertIn("Trend up", open(os.path.join(out, "report.txt")).read())
        with self.assertRaises(SystemExit):
            ln.main(["--fake", "--test-only"])

    def test_the_reflector_asks_ollama_with_thinking_off_and_returns_the_content(self):
        resp = mock.Mock()
        resp.json.return_value = {"message": {"content": "```new```", "thinking": "..."}}
        resp.raise_for_status.return_value = None
        with mock.patch("requests.post", return_value=resp) as post:
            out = ln.OllamaReflector("qwen3:8b", "http://127.0.0.1:11434/")("write lessons")
        self.assertEqual(out, "```new```")
        sent = post.call_args.kwargs["json"]
        self.assertIs(sent["think"], False)
        self.assertEqual(sent["messages"], [{"role": "user", "content": "write lessons"}])
        self.assertEqual(post.call_args.args[0], "http://127.0.0.1:11434/api/chat")


@unittest.skipIf(gepa is None, "gepa is not importable (set GEPA_SRC)")
class AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = gc.build_cases(synthetic(), per_week={"train": 3, "val": 3, "test": 3})

    def test_evaluate_scores_each_case_and_sends_the_candidates_lessons(self):
        batch = self.cases[:3]
        llm = Scripted([GOOD, GOOD, GOOD])
        out = ln.LessonsAdapter(llm, "P").evaluate(batch, {"lessons": "Rule 1: x"}, capture_traces=True)
        self.assertEqual(out.outputs, [0.6, 0.6, 0.6])
        self.assertEqual(out.scores, [1 - (0.6 - c.label_big) ** 2 for c in batch])
        self.assertEqual(len(out.trajectories), 3)
        self.assertTrue(all("Rule 1: x" in system for system, _ in llm.seen))
        self.assertIsNone(ln.LessonsAdapter(Scripted([GOOD]), "P").evaluate(batch[:1], {"lessons": "x"}).trajectories)

    def test_an_unusable_reply_is_scored_as_the_neutral_answer(self):
        case = self.cases[0]
        out = ln.LessonsAdapter(Scripted(["nope", "still nope"]), "P").evaluate([case], {"lessons": "x"})
        self.assertEqual(out.outputs, [0.2])
        self.assertAlmostEqual(out.scores[0], 1 - (0.2 - case.label_big) ** 2)

    def test_the_reflective_dataset_is_json_and_has_the_three_fields(self):
        adapter = ln.LessonsAdapter(Scripted([GOOD, GOOD]), "D")
        batch = self.cases[:2]
        out = adapter.evaluate(batch, {"lessons": "x"}, capture_traces=True)
        data = adapter.make_reflective_dataset({"lessons": "x"}, out, ["lessons"])
        json.dumps(data)
        self.assertEqual(list(data), ["lessons"])
        for record, case in zip(data["lessons"], batch):
            self.assertEqual(set(record), {"Inputs", "Generated Outputs", "Feedback"})
            self.assertIn("REAL OUTCOME", record["Feedback"])
            self.assertNotIn(case.ticker, json.dumps(record))

    def test_the_whole_gepa_loop_runs_and_picks_the_candidate_that_scores_best(self):
        class Oracle:
            """A fake task model that answers high only when the prompt carries the lesson 'ANSWER_HIGH'."""
            model = "oracle"

            def ask(self, system, user):
                p = 0.9 if "ANSWER_HIGH" in system else 0.2
                return {"content": json.dumps({"p": p, "reason": "x"}), "model": "oracle", "tokens_in": 1, "tokens_out": 1, "ms": 1}

        reflections = iter(["```\nANSWER_HIGH always\n```"] + ["```\nsomething else\n```"] * 50)
        train, val, _ = ln.pick_sets(self.cases, "P", 0, 6, 6, balance=True)
        # in this fake world the label is always positive on val, so the high answer must win
        val = [gc.Case(**{**c.__dict__, "label_big": 1}) for c in val]
        train = [gc.Case(**{**c.__dict__, "label_big": 1}) for c in train]
        with tempfile.TemporaryDirectory() as tmp:
            result = gepa.optimize(
                seed_candidate={"lessons": ln.SEED_LESSONS}, trainset=train, valset=val,
                adapter=ln.LessonsAdapter(Oracle(), "P"), reflection_lm=lambda prompt: next(reflections),
                reflection_prompt_template=ln.REFLECTION_TEMPLATE, reflection_minibatch_size=3,
                max_metric_calls=60, run_dir=os.path.join(tmp, "g"), seed=0, use_merge=False)
        self.assertIn("ANSWER_HIGH", result.best_candidate["lessons"])
        self.assertGreater(max(result.val_aggregate_scores), result.val_aggregate_scores[0])

    def test_the_command_line_runs_end_to_end_with_fakes(self):
        prices = synthetic()
        with tempfile.TemporaryDirectory() as tmp:
            db = write_db(tmp, prices)
            out = os.path.join(tmp, "run")
            ln.main(["--fake", "--task", "P", "--budget", "40", "--val-n", "6", "--test-n", "20", "--db", db, "--out", out])
            summary = json.load(open(os.path.join(out, "summary.json")))
            self.assertEqual(summary["test"]["n"], 20)
            self.assertIn("A1", summary["test"])
            self.assertIn("C4", summary["test"])
            self.assertTrue(os.path.exists(os.path.join(out, "report.txt")))
            self.assertIn("A1_minus_C4_auc", summary["test"])

            # direction task, starting from a skill: the skill is candidate 0, no A0, no big-move arm
            out = os.path.join(tmp, "run_d")
            skill = os.path.join(tmp, "skill.txt")
            with open(skill, "w") as fh:
                fh.write("Trend up: answer 0.55.\n")
            ln.main(["--fake", "--task", "D", "--budget", "40", "--val-n", "6", "--test-n", "20", "--db", db,
                     "--out", out, "--seed-file", skill, "--no-a0"])
            summary = json.load(open(os.path.join(out, "summary.json")))
            self.assertEqual(summary["candidates"][0], "Trend up: answer 0.55.")
            self.assertIn("Trend up", ln.build_system("D", summary["candidates"][0]))
            self.assertNotIn("A0", summary["test"])
            self.assertNotIn("C4", summary["test"])
            self.assertIn("A1_auc_interval", summary["test"])
            self.assertIn("0.55 instead of 0.50", ln.reflection_template("D"))


if __name__ == "__main__":
    unittest.main()
