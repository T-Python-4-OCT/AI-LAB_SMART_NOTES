"""DeepSeek compatibility checks using the installed SDK and no network."""

import json
from unittest.mock import patch

import anthropic
import httpx2
from django.test import TestCase, override_settings

from . import ai
from .models import Note
from .test_ai import message, search_request


@override_settings(
    AI_PROVIDER="deepseek", AI_PRACTICE_MODE=False, AI_MODEL="deepseek-flash",
    DEEPSEEK_API_KEY="deepseek-example", ANTHROPIC_API_KEY="claude-example",
)
class DeepSeekTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Workshop", body="Jamie will teach pottery.")
        self.requests = []
        self.responses = []
        sdk = anthropic.Anthropic

        def offline_client(**kwargs):
            transport = httpx2.MockTransport(self.respond)
            return sdk(http_client=httpx2.Client(transport=transport), **kwargs)

        constructor = patch("notes.ai.anthropic.Anthropic", side_effect=offline_client)
        self.client_constructor = constructor.start()
        self.addCleanup(constructor.stop)

    def respond(self, request):
        self.requests.append(request)
        reply = self.responses.pop(0)
        if isinstance(reply, dict):
            name = json.loads(request.content)["tools"][0]["name"]
            return message({
                "type": "tool_use", "id": "toolu_data", "name": name, "input": reply,
            }, "tool_use")
        return reply

    def test_text_requests_use_only_deepseek_credentials(self):
        self.responses.extend([message("A pottery workshop."), message("Jamie.")])
        self.assertEqual(ai.summarize(self.note), "A pottery workshop.")
        self.assertEqual(ai.ask_note(self.note, "Who is teaching?"), "Jamie.")
        for request in self.requests:
            self.assertEqual(str(request.url), "https://api.deepseek.com/anthropic/v1/messages")
            # DeepSeek supports both forms. The installed SDK uses a bearer token.
            self.assertTrue(
                request.headers.get("authorization") == "Bearer deepseek-example"
                or request.headers.get("x-api-key") == "deepseek-example"
            )
            self.assertFalse(any("claude-example" in value for value in request.headers.values()))
            self.assertEqual(json.loads(request.content)["model"], "deepseek-flash")

    def test_tags_and_quiz_use_forced_tools(self):
        pairs = [
            {"question": "Who?", "answer": "Jamie"},
            {"question": "What?", "answer": "Pottery"},
            {"question": "Where?", "answer": "Workshop"},
        ]
        self.responses.extend([{"tags": [" Clay ", "clay"]}, {"questions": pairs}])
        self.assertEqual(ai.suggest_tags(self.note), ["clay"])
        self.assertEqual(ai.quiz(self.note), pairs)
        for request in self.requests:
            body = json.loads(request.content)
            tool = body["tools"][0]
            self.assertNotIn("type", tool)
            self.assertEqual(body["tool_choice"]["type"], "tool")
            self.assertEqual(body["tool_choice"]["name"], tool["name"])
            self.assertEqual(body["thinking"]["type"], "disabled")
            self.assertNotIn("output_config", body)

    def test_malformed_results_are_rejected(self):
        self.responses.extend([message("No tool call"), {"tags": [1]}, {"questions": []}])
        for action in (ai.suggest_tags, ai.suggest_tags, ai.quiz):
            with self.assertRaisesRegex(ai.AIError, "response"):
                action(self.note)

    def test_collection_search_returns_source(self):
        self.responses.extend([search_request("pottery"), message("Jamie.")])
        self.assertEqual(ai.ask_notes("Who teaches pottery?"), ("Jamie.", [self.note]))
        first, second = self.requests
        for request in (first, second):
            self.assertEqual(request.url.host, "api.deepseek.com")
            self.assertEqual(request.url.path, "/anthropic/v1/messages")
        self.assertNotIn("type", json.loads(first.content)["tools"][0])
        self.assertNotIn(self.note.body.encode(), first.content)
        self.assertIn(self.note.body.encode(), second.content)

    @override_settings(DEEPSEEK_API_KEY="")
    def test_missing_key_does_not_fall_back_to_claude(self):
        with self.assertRaises(ai.AIError):
            ai.summarize(self.note)
        self.client_constructor.assert_not_called()

    def test_no_credit_has_a_friendly_message(self):
        self.responses.append(httpx2.Response(402, json={"error": {"message": "private"}}))
        with self.assertRaisesRegex(ai.AIError, "credit") as error:
            ai.summarize(self.note)
        self.assertNotIn("private", str(error.exception))

    @override_settings(AI_PRACTICE_MODE=True)
    def test_practice_stays_local_even_with_a_key(self):
        self.assertIn("Jamie", ai.summarize(self.note))
        self.client_constructor.assert_not_called()
