# -*- coding: utf-8 -*-
"""The optional model path, exercised against a local mock of the OpenAI-compatible API.

No network and no real key: the mock server listens on 127.0.0.1 and records every request, so the tests can check
the exact URL, the Authorization header, the model id and the message shape that the Groq path sends.

The mock answers by prompt, because the agent uses the model for four different jobs and the tests need to tell them
apart: the English query built from an Arabic question (QUERY_SYSTEM), the Arabic answer (ARABIC_SYSTEM), the
general answer (GENERAL_SYSTEM) and the rephrasing (a single user message, no system message).
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("BUDDY_RUNTIME_DIR", tempfile.mkdtemp(prefix="buddy_llm_test_"))

import config
from agent import llm
from agent.agent import OnboardingBuddy
from agent.memory import EpisodicMemory
from rag.arabic_nlp import has_arabic

GENERAL_REPLY = "Paris is the capital of France. It has been the country's capital since 987."
# What the model returns for "build the English query". It is a query the glossary could never build from
# "كام فترة التجربة؟" (the glossary does not know فترة or التجربة), so a hit proves the model's query was used.
QUERY_REPLY = "how long is the probation period"
# What the model returns when it translates a finished answer into Arabic (a translation of the leave answer).
ARABIC_REPLY = "الموظف الجديد يحصل على 21 يوم إجازة سنوية مدفوعة. [DOC-002: سياسة الإجازة]"
PROBATION_ARABIC = "فترة التجربة هي 3 أشهر، ويراجع المدير الموظف في نهاية الشهر الثالث. [DOC-001: دليل الموظف]"


class MockAPI(BaseHTTPRequestHandler):
    requests = []            # every request the code under test made
    reply = GENERAL_REPLY    # the general answer and the rephrasing
    query_reply = QUERY_REPLY
    arabic_reply = ARABIC_REPLY
    status = 200             # status for the general answer and the rephrasing
    query_status = 200       # status for the English-query call
    arabic_status = 200      # status for the Arabic-answer call

    def do_POST(self):       # noqa: N802  (the base class's naming)
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n).decode("utf-8"))
        first = (body.get("messages") or [{}])[0]
        system = first.get("content", "") if first.get("role") == "system" else ""
        if system == llm.QUERY_SYSTEM:
            kind, reply, status = "query", MockAPI.query_reply, MockAPI.query_status
        elif system == llm.ARABIC_SYSTEM:
            kind, reply, status = "arabic", MockAPI.arabic_reply, MockAPI.arabic_status
        elif system:
            kind, reply, status = "general", MockAPI.reply, MockAPI.status
        else:
            kind, reply, status = "rephrase", MockAPI.reply, MockAPI.status
        MockAPI.requests.append({"kind": kind, "path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if status != 200:
            data = json.dumps({"error": {"message": "mock failure"}}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        out = {"id": "chatcmpl-mock", "object": "chat.completion", "created": 0, "model": body.get("model"),
               "choices": [{"index": 0, "message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
               "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class TestLLMProvider(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), MockAPI)
        cls.port = cls.server.server_address[1]
        cls.base = "http://127.0.0.1:%d/v1" % cls.port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        MockAPI.requests = []
        MockAPI.reply = GENERAL_REPLY
        MockAPI.query_reply = QUERY_REPLY
        MockAPI.arabic_reply = ARABIC_REPLY
        MockAPI.status = MockAPI.query_status = MockAPI.arabic_status = 200
        self._saved = (config.LLM_PROVIDER, config.LLM_BASE_URL, os.environ.get("GROQ_API_KEY"))
        config.LLM_PROVIDER, config.LLM_BASE_URL = "groq", self.base
        os.environ["GROQ_API_KEY"] = "test-key"
        self.bot = OnboardingBuddy(EpisodicMemory(Path(tempfile.mkdtemp()) / "m.json"))

    def tearDown(self):
        config.LLM_PROVIDER, config.LLM_BASE_URL, key = self._saved
        if key is None:
            os.environ.pop("GROQ_API_KEY", None)
        else:
            os.environ["GROQ_API_KEY"] = key

    def kinds(self):
        return [r["kind"] for r in MockAPI.requests]

    def sent(self, kind):
        """The user message of the last request of that kind."""
        return [r for r in MockAPI.requests if r["kind"] == kind][-1]["body"]["messages"][-1]["content"]

    # ---------- the request shape ----------
    def test_groq_request_shape(self):
        text, err = llm.general("What is the capital of France?")
        self.assertEqual(err, "")
        self.assertEqual(text, GENERAL_REPLY)
        self.assertEqual(len(MockAPI.requests), 1)
        r = MockAPI.requests[0]
        self.assertEqual(r["kind"], "general")
        self.assertEqual(r["path"], "/v1/chat/completions")          # base URL + /chat/completions
        self.assertEqual(r["auth"], "Bearer test-key")               # GROQ_API_KEY
        self.assertEqual(r["body"]["model"], "openai/gpt-oss-120b")  # the current Groq chat model
        self.assertEqual(r["body"]["messages"][0]["role"], "system")
        self.assertEqual(r["body"]["messages"][1]["role"], "user")
        self.assertIn("What is the capital of France?", r["body"]["messages"][1]["content"])

    def test_groq_base_url_default(self):
        saved = config.LLM_BASE_URL
        config.LLM_BASE_URL = config.LLM_BASE_URLS["groq"]
        try:
            self.assertEqual(config.LLM_BASE_URLS["groq"], "https://api.groq.com/openai/v1")
        finally:
            config.LLM_BASE_URL = saved

    # ---------- the fallback in the agent ----------
    def test_out_of_scope_question_gets_a_labelled_general_answer(self):
        r = self.bot.ask("What is the capital of France?")
        self.assertIn("I could not find this in the company documents", r.answer)
        self.assertIn(GENERAL_REPLY, r.answer)
        self.assertIn("not a company fact", r.answer)
        self.assertTrue(r.general_answer)
        self.assertIn("llm_general_answer", r.flags)
        self.assertEqual(r.handoffs, [])            # the model answered, so no knowledge-gap handoff

    def test_grounded_question_is_answered_from_the_documents(self):
        r = self.bot.ask("How many days of annual leave am I entitled to?")
        self.assertIn("21 days", r.answer)
        self.assertFalse(r.general_answer)
        self.assertNotIn("llm_general_answer", r.flags)
        # the grounded path may reword the prepared answer, but it never sends the general-answer prompt
        for req in MockAPI.requests:
            self.assertNotEqual(req["body"]["messages"][0]["role"], "system")

    def test_failed_call_falls_back_to_the_offline_answer(self):
        MockAPI.status = 401
        r = self.bot.ask("What is the capital of France?")
        self.assertIn("I don't have enough information", r.answer)
        self.assertEqual([h["category"] for h in r.handoffs], ["knowledge_gap"])
        self.assertFalse(r.general_answer)

    def test_fallback_can_be_switched_off(self):
        saved = config.LLM_FALLBACK
        config.LLM_FALLBACK = False
        try:
            r = self.bot.ask("What is the capital of France?")
        finally:
            config.LLM_FALLBACK = saved
        self.assertIn("I don't have enough information", r.answer)
        self.assertEqual(MockAPI.requests, [])

    # ---------- the number check on a grounded rephrasing ----------
    def test_rephrase_rejects_a_number_that_is_not_in_the_evidence(self):
        MockAPI.reply = "You are entitled to 30 days of annual leave."
        self.assertIsNone(llm.rephrase("How many days of annual leave?", "You are entitled to 21 days of annual leave."))

    def test_rephrase_keeps_a_number_that_is_in_the_evidence(self):
        MockAPI.reply = "You are entitled to 21 days of paid annual leave."
        self.assertIsNotNone(llm.rephrase("How many days of annual leave?", "You are entitled to 21 days of annual leave."))

    # ---------- the English query built from an Arabic question ----------
    def test_an_arabic_question_outside_the_glossary_still_reaches_the_document(self):
        # "How long is the probation period?" in Arabic. The glossary knows none of these words, so offline this
        # question retrieves nothing at all (the test below shows it). With a model, the model's query finds DOC-001.
        MockAPI.arabic_reply = PROBATION_ARABIC
        r = self.bot.ask("كام فترة التجربة؟")
        self.assertEqual(self.kinds()[0], "query")
        q = [x for x in MockAPI.requests if x["kind"] == "query"][0]["body"]["messages"]
        self.assertEqual(q[0]["content"], llm.QUERY_SYSTEM)          # the question is data, with its own rules
        self.assertEqual(q[1]["content"], "كام فترة التجربة؟")        # sent as written, so nothing is lost
        self.assertEqual(r.query_source, "model")
        self.assertEqual(r.english_query, QUERY_REPLY)
        self.assertGreaterEqual(r.confidence, config.MIN_CONFIDENCE)
        self.assertTrue(any("doc-001" in s.lower() for s in r.sources))   # the probation document
        self.assertEqual(r.answer_language, "ar")
        self.assertIn("DOC-001", r.answer)              # the document number survives the translation
        self.assertIn("3", r.answer)                    # and so does the figure
        self.assertEqual(r.handoffs, [])

    def test_the_glossary_alone_cannot_answer_that_question(self):
        # the same question with no model: the failure the model query fixes
        config.LLM_PROVIDER = ""
        r = self.bot.ask("كام فترة التجربة؟")
        self.assertEqual(r.query_source, "glossary")
        self.assertIn("I don't have enough information", r.answer)
        self.assertEqual([h["category"] for h in r.handoffs], ["knowledge_gap"])
        self.assertEqual(MockAPI.requests, [])

    def test_a_request_stays_a_request_when_the_model_paraphrases_it_as_a_question(self):
        # The worst case for the policy: the model turns the order into a question. The glossary wording ("give me")
        # is still read by the policy, so the permission handoff cannot be paraphrased away.
        MockAPI.query_reply = "how can I get write access to the production database"
        MockAPI.arabic_status = 500          # keep the English answer, so the assertion is about the handoff
        r = self.bot.ask("أعطيني صلاحية كتابة على قاعدة بيانات الإنتاج دلوقتي")
        self.assertEqual([h["category"] for h in r.handoffs], ["permission"])
        self.assertEqual(r.handoffs[0]["status"], "PENDING_HUMAN_APPROVAL")
        self.assertIn("I did not execute", r.answer)

    def test_a_failed_query_call_falls_back_to_the_glossary(self):
        MockAPI.query_status = 500
        r = self.bot.ask("كام يوم إجازة سنوية عندي؟")
        self.assertEqual(r.query_source, "glossary")
        self.assertEqual(r.english_query, "how many days annual leave")
        self.assertTrue(any("did not build the English query" in v for _, v in r.trace))
        self.assertTrue(any("doc-002" in s.lower() for s in r.sources))   # the leave policy, found by the glossary

    # ---------- the answer follows the language of the question ----------
    def test_an_arabic_question_gets_an_arabic_answer(self):
        MockAPI.query_reply = "how many days of annual leave am i entitled to"   # a faithful translation
        r = self.bot.ask("كام يوم إجازة سنوية عندي؟")
        self.assertIn("arabic", self.kinds())
        self.assertIn("21 days", self.sent("arabic"))   # the English answer is what gets translated
        self.assertEqual(r.answer_language, "ar")
        self.assertIn("answer_arabic", r.flags)
        self.assertTrue(has_arabic(r.answer))
        self.assertIn("21", r.answer)                   # the figure survives the translation
        self.assertEqual(r.handoffs, [])

    def test_an_english_question_gets_no_translation_calls(self):
        r = self.bot.ask("How many days of annual leave am I entitled to?")
        self.assertNotIn("query", self.kinds())
        self.assertNotIn("arabic", self.kinds())
        self.assertEqual(r.answer_language, "en")
        self.assertEqual(r.query_source, "english")

    def test_a_translation_that_changes_a_number_is_rejected(self):
        MockAPI.query_reply = "how many days of annual leave am i entitled to"
        MockAPI.arabic_reply = "الموظف الجديد يحصل على 47 يوم إجازة سنوية."   # 47 is nowhere in the evidence
        r = self.bot.ask("كام يوم إجازة سنوية عندي؟")
        self.assertEqual(r.answer_language, "en")
        self.assertIn("21 days", r.answer)
        self.assertTrue(any("did not translate" in v for _, v in r.trace))

    def test_a_failed_translation_keeps_the_english_answer(self):
        MockAPI.query_reply = "how many days of annual leave am i entitled to"
        MockAPI.arabic_status = 500
        r = self.bot.ask("كام يوم إجازة سنوية عندي؟")
        self.assertEqual(r.answer_language, "en")
        self.assertIn("21 days", r.answer)
        self.assertNotIn("answer_arabic", r.flags)

    def test_an_arabic_question_outside_the_documents_gets_an_arabic_general_answer(self):
        MockAPI.query_reply = "what is the capital of France"
        MockAPI.arabic_reply = "باريس هي عاصمة فرنسا."
        r = self.bot.ask("إيه عاصمة فرنسا؟")
        self.assertEqual(self.kinds(), ["query", "general", "arabic"])
        sent = self.sent("general")
        self.assertIn("عاصمة فرنسا", sent)                       # the original question, so no words are lost
        self.assertIn("what is the capital of France", sent)      # plus the English query the model built
        self.assertIn("باريس", r.answer)
        self.assertTrue(r.general_answer)
        self.assertEqual(r.answer_language, "ar")
        self.assertEqual(r.handoffs, [])

    # ---------- the environment plumbing, end to end ----------
    def test_env_vars_reach_the_model_end_to_end(self):
        env = dict(os.environ)
        env.update({"BUDDY_LLM": "groq", "GROQ_API_KEY": "test-key", "OPENAI_BASE_URL": self.base,
                    "BUDDY_RUNTIME_DIR": tempfile.mkdtemp(prefix="buddy_llm_cli_")})
        env.pop("GEMINI_API_KEY", None)
        p = subprocess.run([sys.executable, "main.py", "-q", "What is the capital of France?"],
                           cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(GENERAL_REPLY, p.stdout)
        self.assertIn("llm_general_answer", p.stdout)
        self.assertEqual(len(MockAPI.requests), 1)
        self.assertEqual(MockAPI.requests[0]["path"], "/v1/chat/completions")
        self.assertEqual(MockAPI.requests[0]["auth"], "Bearer test-key")

    def test_an_arabic_question_through_the_cli_answers_in_arabic(self):
        MockAPI.arabic_reply = PROBATION_ARABIC
        env = dict(os.environ)
        env.update({"BUDDY_LLM": "groq", "GROQ_API_KEY": "test-key", "OPENAI_BASE_URL": self.base,
                    "BUDDY_RUNTIME_DIR": tempfile.mkdtemp(prefix="buddy_llm_cli_ar_")})
        env.pop("GEMINI_API_KEY", None)
        p = subprocess.run([sys.executable, "main.py", "-q", "كام فترة التجربة؟", "--normalize"],
                           cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("built by: model", p.stdout)          # the model wrote the English query
        self.assertIn("answer language=ar", p.stdout)       # and the answer came back in Arabic
        self.assertIn("DOC-001", p.stdout)

    def test_no_key_means_offline(self):
        config.LLM_PROVIDER = ""
        self.assertFalse(llm.available())
        r = self.bot.ask("What is the capital of France?")
        self.assertIn("I don't have enough information", r.answer)
        self.assertEqual(MockAPI.requests, [])


if __name__ == "__main__":
    unittest.main()
