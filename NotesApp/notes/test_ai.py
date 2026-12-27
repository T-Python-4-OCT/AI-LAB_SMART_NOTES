"""Exercise the real Claude SDK using only in-memory HTTP responses."""

import json
from unittest.mock import patch

import anthropic
import httpx2
from django.db import DatabaseError
from django.test import TestCase, override_settings

from . import ai
from .models import Note


def message(text, reason="end_turn"):
    block = {"type": "text", "text": text} if isinstance(text, str) else text
    return httpx2.Response(200, json={
        "id": "msg_test", "type": "message", "model": "test-model", "role": "assistant",
        "content": [block], "stop_reason": reason, "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
    })


def search_request(word):
    return message({
        "type": "tool_use", "name": "search_notes", "id": "toolu_1",
        "input": {"word": word},
    }, "tool_use")


@override_settings(
    AI_PROVIDER="anthropic", AI_PRACTICE_MODE=False,
    ANTHROPIC_API_KEY="example", AI_MODEL="test-model",
)
class ClaudeTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Workshop", body="Jamie will teach pottery.")
        self.requests = []
        self.responses = []
        client = anthropic.Anthropic(
            api_key="example", max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(self.respond)),
        )
        self.addCleanup(client.close)
        self.client_patch = patch("notes.ai.anthropic.Anthropic", return_value=client)
        self.constructor = self.client_patch.start()
        self.addCleanup(self.client_patch.stop)

    def respond(self, request):
        self.requests.append(json.loads(request.content))
        return self.responses.pop(0)

    def test_single_question_is_separate_from_system_instructions(self):
        self.responses.append(message("Jamie."))
        question = "Who will teach pottery?"
        self.assertEqual(ai.ask_note(self.note, question), "Jamie.")
        request = self.requests[0]
        data = json.loads(request["messages"][0]["content"])
        self.assertEqual(data["body"], self.note.body)
        self.assertEqual(data["question"], question)
        self.assertNotIn(question, request["system"])
        self.assertEqual(request["model"], "test-model")

    def test_tags_are_structured_normalized_and_deduplicated(self):
        self.responses.append(message('{"tags":[" Pottery ", "clay","POTTERY"]}'))
        self.assertEqual(ai.suggest_tags(self.note), ["pottery", "clay"])
        self.assertEqual(self.requests[0]["output_config"]["format"]["type"], "json_schema")

    def test_multiword_tag_rejected(self):
        self.responses.append(message('{"tags":["Team meeting"]}'))
        with self.assertRaises(ai.AIError):
            ai.suggest_tags(self.note)

    def test_blank_tag_rejected(self):
        self.responses.append(message('{"tags":["  "]}'))
        with self.assertRaises(ai.AIError):
            ai.suggest_tags(self.note)

    def test_incomplete_quiz_rejected(self):
        self.responses.append(message('{"questions":[{"question":"Who?","answer":"Jamie"}]}'))
        with self.assertRaises(ai.AIError):
            ai.quiz(self.note)

    def test_three_quiz_pairs(self):
        pairs = [
            {"question": "Who?", "answer": "Jamie"},
            {"question": "What?", "answer": "Pottery"},
            {"question": "Where?", "answer": "Workshop"},
        ]
        self.responses.append(message(json.dumps({"questions": pairs})))
        self.assertEqual(ai.quiz(self.note), pairs)

    def test_search_uses_real_database_and_only_returns_matches_to_claude(self):
        Note.objects.create(title="Other", body="Unrelated private information.")
        self.responses.extend([search_request("POTTERY"), message("Jamie.")])
        with self.assertLogs("notes.ai", level="INFO") as usage:
            answer, sources = ai.ask_notes("Who will teach pottery?")
        self.assertEqual(len(usage.records), 2)
        self.assertNotIn("pottery", str(usage.output))
        self.assertEqual(sources, [self.note])
        self.assertEqual(answer, "Jamie.")
        self.assertEqual(len(self.requests), 2)
        self.assertNotIn(self.note.body, str(self.requests[0]))
        self.assertIn(self.note.body, str(self.requests[1]))
        self.assertNotIn("Unrelated", str(self.requests))

    def test_collection_cannot_answer_without_evidence(self):
        self.responses.append(message("A guess without a search."))
        self.assertEqual(ai.ask_notes("Who paid?"), (ai.MISSING, []))

    def test_no_matches_override_an_unsupported_answer(self):
        self.responses.extend([search_request("payment"), message("A guess.")])
        self.assertEqual(ai.ask_notes("Who paid?"), (ai.MISSING, []))

    def test_search_failure_does_not_send_database_details(self):
        self.responses.extend([search_request("pottery"), message("No results.")])
        with patch.object(Note.objects, "filter", side_effect=DatabaseError("private error")):
            with self.assertRaisesRegex(ai.AIError, "search"):
                ai.ask_notes("Who will teach pottery?")
        self.assertNotIn("private error", str(self.requests))

    def test_incomplete_text_rejected(self):
        self.responses.append(message("partial", "max_tokens"))
        with self.assertRaises(ai.AIError):
            ai.summarize(self.note)

    def test_authentication_error_does_not_disclose_provider_details(self):
        self.responses.append(httpx2.Response(401, json={
            "type": "error", "error": {"type": "authentication_error", "message": "secret"},
        }))
        with self.assertRaisesRegex(ai.AIError, "key") as error:
            ai.summarize(self.note)
        self.assertNotIn("secret", str(error.exception))

    def test_connection_timeout_rate_limit_and_unknown_error(self):
        request = httpx2.Request("POST", "https://example.com")
        errors = [
            (anthropic.APITimeoutError(request), "too long"),
            (anthropic.APIConnectionError(request=request), "connection"),
            (anthropic.RateLimitError("secret", response=httpx2.Response(429, request=request),
                                      body=None), "minute"),
            (RuntimeError("secret"), "unavailable"),
        ]
        for failure, hint in errors:
            self.constructor.side_effect = failure
            with self.subTest(hint=hint), self.assertRaisesRegex(ai.AIError, hint) as error:
                ai.summarize(self.note)
            self.assertNotIn("secret", str(error.exception))

    @override_settings(ANTHROPIC_API_KEY="")
    def test_missing_key_and_oversized_inputs_do_not_call_provider(self):
        with self.assertRaisesRegex(ai.AIError, "key"):
            ai.summarize(self.note)
        self.note.body = "x" * 12_001
        with self.assertRaisesRegex(ai.AIError, "12,000"):
            ai.summarize(self.note)
        with self.assertRaisesRegex(ai.AIError, "300"):
            ai.ask_notes("x" * 301)
        self.constructor.assert_not_called()

    def test_quiz_boundaries(self):
        self.note.body = "x" * 12001
        with self.assertRaisesRegex(ai.AIError, "12,000"):
            ai.quiz(self.note)
        self.constructor.assert_not_called()
        self.note.body = "Hello."
        self.responses.append(httpx2.Response(401, json={"error": {"message": "private"}}))
        with self.assertRaisesRegex(ai.AIError, "key"):
            ai.quiz(self.note)
