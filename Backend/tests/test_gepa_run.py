"""Run from Backend/:  .venv/bin/python -m unittest tests.test_gepa_run -v

No network: the model is replaced by fakes and by a mocked `requests`.
"""
import json
import os
import tempfile
import unittest
from unittest import mock

import requests

from experiments.gepa import cases as gc
from experiments.gepa import run as rn
from tests.test_gepa_cases import synthetic

class Scripted:
    """Replies from a list, in order; an Exception item is raised instead."""

    model = "scripted"

    def __init__(self, items):
        self.items, self.seen = list(items), []

    def ask(self, system, user):
        self.seen.append((system, user))
        item = self.items.pop(0)
        if isinstance(item, Exception):
            raise item
        return {"content": item, "model": self.model, "tokens_in": 100, "tokens_out": 10, "ms": 7}


GOOD = json.dumps({"p": 0.6, "reason": "ok"})


class ParseTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(rn.parse_reply('{"p": 0.25, "reason": "x"}'), (0.25, "x"))
        self.assertEqual(rn.parse_reply('{"p": 1, "reason": "x"}'), (1.0, "x"))
        self.assertEqual(rn.parse_reply('{"p": 0}'), (0.0, ""))

    def test_invalid(self):
        for bad in ("", "nope", "[0.5]", "{}", '{"p": "0.5"}', '{"p": true}', '{"p": null}', '{"p": 1.2}',
                    '{"p": -0.1}', '{"p": NaN}', None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rn.parse_reply(bad)


class CacheTests(unittest.TestCase):
    def test_second_ask_is_free_and_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "c", "x.jsonl")
            inner = rn.FakeLLM()
            cache = rn.CachedLLM(inner, path)
            first = cache.ask("sys", "user")
            second = cache.ask("sys", "user")
            self.assertEqual(inner.calls, 1)
            self.assertEqual((first["cached"], second["cached"]), (False, True))
            self.assertEqual(first["content"], second["content"])
            reopened = rn.CachedLLM(rn.FakeLLM(), path)
            reopened.ask("sys", "user")
            self.assertEqual((reopened.hits, reopened.misses), (1, 0))
            reopened.ask("sys", "another user")
            self.assertEqual(reopened.misses, 1)
            self.assertEqual(open(os.path.join(tmp, "c", ".gitignore")).read().strip(), "*")

    def test_key_depends_on_model_system_and_user(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = rn.CachedLLM(rn.FakeLLM(), os.path.join(tmp, "a.jsonl"))
            other = rn.FakeLLM()
            other.model = "bigger"
            b = rn.CachedLLM(other, os.path.join(tmp, "b.jsonl"))
            keys = {a.key("s", "u"), a.key("s2", "u"), a.key("s", "u2"), b.key("s", "u")}
            self.assertEqual(len(keys), 4)

    def test_a_failed_call_is_not_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.jsonl")
            cache = rn.CachedLLM(Scripted([requests.ConnectionError("down"), GOOD]), path)
            with self.assertRaises(requests.RequestException):
                cache.ask("s", "u")
            self.assertEqual(cache.misses, 0)
            self.assertEqual(cache.ask("s", "u")["content"], GOOD)
            self.assertEqual(len(open(path).read().strip().splitlines()), 1)


class OllamaTests(unittest.TestCase):
    def fake_response(self, body):
        resp = mock.Mock()
        resp.json.return_value = body
        resp.raise_for_status.return_value = None
        return resp

    def test_request_shape(self):
        llm = rn.OllamaLLM("qwen3:8b", "http://127.0.0.1:11434/")
        body = {"message": {"role": "assistant", "content": GOOD}, "prompt_eval_count": 321, "eval_count": 12}
        with mock.patch("requests.post", return_value=self.fake_response(body)) as post:
            reply = llm.ask("SYS", "USER")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "http://127.0.0.1:11434/api/chat")
        self.assertNotIn("headers", kwargs)
        sent = kwargs["json"]
        self.assertEqual(sent["model"], "qwen3:8b")
        self.assertIs(sent["stream"], False)
        self.assertEqual(sent["messages"], [{"role": "system", "content": "SYS"}, {"role": "user", "content": "USER"}])
        self.assertEqual(sent["options"]["temperature"], 0)
        self.assertIs(sent["think"], False)
        self.assertEqual(sent["format"], rn.SCHEMA)
        self.assertEqual((reply["tokens_in"], reply["tokens_out"], reply["content"], reply["model"]), (321, 12, GOOD, "qwen3:8b"))

    def test_a_network_error_becomes_a_request_exception(self):
        llm = rn.OllamaLLM()
        with mock.patch("requests.post", side_effect=requests.ConnectionError("refused")):
            with self.assertRaises(requests.RequestException):
                llm.ask("s", "u")

    def test_check_says_what_is_missing(self):
        llm = rn.OllamaLLM("qwen3:8b")
        with mock.patch("requests.get", side_effect=requests.ConnectionError("refused")):
            with self.assertRaisesRegex(RuntimeError, "ollama serve"):
                llm.check()
        with mock.patch("requests.get", return_value=self.fake_response({"models": [{"name": "llama3:8b"}]})):
            with self.assertRaisesRegex(RuntimeError, "ollama pull qwen3:8b"):
                llm.check()
        with mock.patch("requests.get", return_value=self.fake_response({"models": [{"name": "qwen3:8b"}]})):
            llm.check()


class CaseRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = gc.build_cases(synthetic(), per_week={"train": 3, "val": 3, "test": 3})
        cls.case = cls.cases[0]

    def test_the_prompt_is_exactly_the_case_text(self):
        llm = Scripted([GOOD])
        result = rn.answer_case(llm, "SYS", self.case)
        self.assertEqual(llm.seen, [("SYS", self.case.text)])
        self.assertTrue(result["valid"])
        self.assertEqual((result["p"], result["attempts"], result["tokens_in"], result["ms"]), (0.6, 1, 100, 7))
        for system in (t["system"] for t in rn.TASKS.values()):
            self.assertNotIn(self.case.ticker, system)

    def test_a_bad_answer_gets_one_more_try_that_says_what_was_wrong(self):
        llm = Scripted(["not json", GOOD])
        result = rn.answer_case(llm, "SYS", self.case)
        self.assertTrue(result["valid"])
        self.assertEqual(result["attempts"], 2)
        self.assertIn("invalid", llm.seen[1][1])
        self.assertTrue(llm.seen[1][1].startswith(self.case.text))
        self.assertEqual(result["tokens_in"], 200)

    def test_two_bad_answers_are_invalid_and_scored_as_neutral(self):
        result = rn.answer_case(Scripted(["x", '{"p": 5}']), "SYS", self.case)
        self.assertFalse(result["valid"])
        self.assertIsNone(result["p"])
        self.assertIn("outside", result["error"])
        self.assertEqual(rn.used_p(result, 0.2), 0.2)

    def test_a_network_error_is_retried_with_the_same_prompt(self):
        llm = Scripted([requests.ConnectionError("down"), GOOD])
        result = rn.answer_case(llm, "SYS", self.case)
        self.assertTrue(result["valid"])
        self.assertEqual(llm.seen[0], llm.seen[1])

    def test_two_network_errors_give_an_invalid_result_not_a_crash(self):
        result = rn.answer_case(Scripted([requests.ConnectionError("a"), requests.ConnectionError("b")]), "S", self.case)
        self.assertFalse(result["valid"])
        self.assertEqual(result["error"], "b")

    def test_run_cases_keeps_the_order(self):
        subset = self.cases[:30]
        results = rn.run_cases(rn.FakeLLM(), "SYS", subset, workers=3)
        self.assertEqual([r["id"] for r in results], [c.id for c in subset])
        again = rn.run_cases(rn.FakeLLM(), "SYS", subset, workers=1)
        self.assertEqual([r["p"] for r in results], [r["p"] for r in again])

    def test_the_fake_never_sees_the_label(self):
        flipped = gc.Case(**{**self.case.__dict__, "label_beat": 1 - self.case.label_beat})
        self.assertEqual(rn.FakeLLM().ask("s", self.case.text), rn.FakeLLM().ask("s", flipped.text))

    def test_tasks_point_at_real_label_fields(self):
        for spec in rn.TASKS.values():
            self.assertTrue(hasattr(self.case, spec["label"]))
            self.assertIn(str(spec["base_rate"]), spec["system"])

    def test_the_answer_asks_for_the_analysis_first_and_the_number_last(self):
        fields = list(rn.SCHEMA["properties"])
        self.assertEqual(fields[-1], "p")
        self.assertEqual(sorted(rn.SCHEMA["required"]), sorted(fields))
        for name in ("chart", "indicators", "big_move_tool", "compare", "filings", "reason"):
            self.assertIn(name, fields[:-1])
        full = json.dumps({f: ("x" if f != "p" else 0.37) for f in fields})
        self.assertEqual(rn.parse_reply(full), (0.37, "x"))

    def test_prompts_say_the_input_is_the_past_and_name_the_tools(self):
        for key, spec in rn.TASKS.items():
            days = "NEXT 10 trading days" if key == "T" else "NEXT 5 trading days"
            for word in ("PAST", days, "big-move", "8-K", "two decimals", "do not give every stock the same answer"):
                self.assertIn(word, spec["system"], (key, word))
        self.assertIn("does not tell you the direction", rn.TASKS["D"]["system"])
        self.assertNotIn("neutral answer", rn.TASKS["D"]["system"])  # no anchor on one number

    def test_spread_covers_every_week(self):
        train = [c for c in self.cases if c.split == "train"]
        picked = rn.spread(train, 21)
        self.assertEqual(len(picked), 21)
        self.assertEqual(len({c.week for c in picked}), 21)
        self.assertEqual(rn.spread(train[:4], 10), train[:4])


class SmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = gc.build_cases(synthetic(), per_week={"train": 3, "val": 3, "test": 3})

    def run_smoke(self, inner, task="D", n=20):
        with tempfile.TemporaryDirectory() as tmp:
            cached = rn.CachedLLM(inner, os.path.join(tmp, "s.jsonl"))
            return rn.smoke(cached, inner, task, self.cases, n=n)

    def test_a_healthy_model_passes_both_gates(self):
        report = self.run_smoke(rn.FakeLLM())
        self.assertEqual(report["cases"], 20)
        self.assertEqual(report["valid_rate"], 1.0)
        self.assertEqual(report["same_answer_rate"], 1.0)
        self.assertTrue(all(report["gates"].values()), report)
        self.assertIn("PASS", rn.format_report(report))

    def test_the_report_compares_the_model_with_the_big_move_tool_alone(self):
        report = self.run_smoke(rn.FakeLLM(), task="P", n=20)
        self.assertIn("model_auc", report)
        self.assertIn("tool_auc", report)
        self.assertGreater(report["tool_auc"], 0.0)  # the tool has a score for every case
        self.assertIn("big-move tool alone", rn.format_report(report))

    def test_unreadable_answers_fail_the_valid_gate(self):
        report = self.run_smoke(rn.FakeLLM(content="Sure! The stock will go up."))
        self.assertEqual(report["valid_rate"], 0.0)
        self.assertFalse(report["gates"]["valid_rate >= 0.95"])
        self.assertIn("FAIL", rn.format_report(report))

    def test_a_model_that_always_says_the_same_number_fails_the_variation_gate(self):
        report = self.run_smoke(rn.FakeLLM(content='{"p": 0.5, "reason": "flat"}'))
        self.assertEqual(report["valid_rate"], 1.0)
        self.assertEqual(report["p_distinct_2dp"], 1)
        self.assertFalse(report["gates"]["p_distinct_2dp >= 5 and p_std >= 0.02"])

    def test_the_smoke_set_comes_only_from_train(self):
        spy = Scripted([GOOD] * 100)
        with tempfile.TemporaryDirectory() as tmp:
            rn.smoke(rn.CachedLLM(spy, os.path.join(tmp, "s.jsonl")), spy, "P", self.cases, n=5, repeat=0)
        train_texts = {c.text for c in self.cases if c.split == "train"}
        self.assertTrue(all(user in train_texts for _, user in spy.seen))


if __name__ == "__main__":
    unittest.main()
