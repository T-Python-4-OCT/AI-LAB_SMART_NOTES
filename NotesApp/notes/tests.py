import json
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import anthropic
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from . import ai
from .models import Note


class NoteTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_list_page_shows_the_note(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Python lists")

    def test_detail_page_shows_the_body(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "A list keeps items in order.")

    def test_detail_displays_separate_escaped_tags(self):
        self.note.tags = "Python, <b>lists</b>"
        self.note.save()
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "<li>Python</li>")
        self.assertContains(response, "<li>&lt;b&gt;lists&lt;/b&gt;</li>")

    def test_can_create_a_note(self):
        self.client.post(reverse("note_create"), {"title": "Django", "body": "A web framework."})
        self.assertTrue(Note.objects.filter(title="Django").exists())


    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(title="Shopping", body="Milk and bread")

        response = self.client.get(reverse("note_list"), {"q": "milk"})

        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")

    def test_can_edit_a_note(self):
        url = reverse("note_edit", args=[self.note.pk])
        self.assertContains(self.client.get(url), self.note.title)

        response = self.client.post(url, {"title": "Updated", "body": "New body."})

        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Updated")
        self.assertEqual(self.note.body, "New body.")

    def test_edit_warns_about_saved_ai_results_only_when_body_changes(self):
        self.note.summary = "Old summary"
        self.note.tags = "lists"
        self.note.save()
        url = reverse("note_edit", args=[self.note.pk])
        data = {"title": "Renamed", "body": self.note.body}
        self.assertNotContains(self.client.post(url, data, follow=True), "out of date")
        data["body"] = "Different topic"
        response = self.client.post(url, data, follow=True)
        self.assertContains(response, "out of date")
        self.note.refresh_from_db()
        self.assertEqual((self.note.summary, self.note.tags), ("Old summary", "lists"))

    def test_delete_get_escapes_title_and_keeps_note(self):
        self.note.title = "<b>Test</b>"
        self.note.save()
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))

        self.assertContains(response, "&lt;b&gt;Test&lt;/b&gt;")
        self.assertNotContains(response, self.note.title)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_delete_post_deletes_note_and_redirects(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))

        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())
        self.assertRedirects(response, reverse("note_list"))


@override_settings(AI_PRACTICE_MODE=True)
class AITests(TestCase):
    def setUp(self):
        endpoint = patch.dict("os.environ", ANTHROPIC_BASE_URL="")
        endpoint.start()
        self.addCleanup(endpoint.stop)
        self.note = Note.objects.create(title="Lists", body="Lists keep items in order.")
        client = patch("notes.ai.anthropic.Anthropic")
        self.addCleanup(client.stop)
        self.api = client.start()
        self.messages = self.api.return_value.messages

    def url(self, name):
        return reverse(name, args=[self.note.pk])


class SummaryTests(AITests):
    def test_practice_summary_is_saved_and_displayed(self):
        url = self.url("note_summarize")
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, follow=True)
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)
        self.assertContains(response, self.note.summary)
        self.api.assert_not_called()

    @override_settings(AI_PRACTICE_MODE=False, AI_MODEL="test-model")
    @patch("builtins.print")
    def test_summary_uses_configured_model_and_text_blocks(self, output):
        self.messages.create.return_value = SimpleNamespace(
            usage=SimpleNamespace(input_tokens=300, output_tokens=100),
            stop_reason="end_turn",
            content=[SimpleNamespace(type="text", text="Ordered items.")],
        )
        self.client.post(self.url("note_summarize"))
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Ordered items.")
        output.assert_called_once_with("AI tokens: 300 input, 100 output")
        self.assertEqual(self.messages.create.call_args.kwargs["model"], "test-model")


@override_settings(AI_PRACTICE_MODE=False)
class ErrorTests(AITests):
    def test_service_errors_preserve_summary_and_hide_details(self):
        self.note.summary = "Keep this"
        self.note.save()
        for error, message in [
            (anthropic.AuthenticationError, "authentication failed"),
            (anthropic.RateLimitError, "Too many"),
            (anthropic.APIStatusError, "service returned an error"),
            (anthropic.APIConnectionError, "Could not connect"),
        ]:
            with self.subTest(error=error):
                if error is anthropic.APIConnectionError:
                    failure = error(request=Mock(), message="private details")
                else:
                    failure = error("private details", response=Mock(), body=None)
                self.messages.create.side_effect = failure
                response = self.client.post(self.url("note_summarize"), follow=True)
                self.assertContains(response, message, count=1)
                self.assertNotContains(response, "private details")
                self.note.refresh_from_db()
                self.assertEqual(self.note.summary, "Keep this")

    def test_incomplete_and_empty_responses_are_rejected(self):
        with self.assertRaises(ai.AIError):
            ai.get_text(SimpleNamespace(stop_reason="max_tokens"))
        with self.assertRaises(ai.AIError):
            ai.get_text(SimpleNamespace(stop_reason="end_turn", content=[]))


class QuestionTests(AITests):
    def test_question_requires_post_and_valid_length(self):
        url = self.url("note_ask")
        self.assertEqual(self.client.get(url).status_code, 405)
        for question in ["  ", "x" * 301]:
            response = self.client.post(url, {"question": question}, follow=True)
            self.assertContains(response, "1 to 300 characters")
        response = self.client.post(url, {"question": "x" * 300})
        self.assertContains(response, "Practice mode")
        self.api.assert_not_called()

    @patch("notes.views.ask_ai", return_value="<script>bad()</script>")
    def test_question_includes_note_and_escapes_answer(self, ask):
        response = self.client.post(self.url("note_ask"), {"question": "What order?"})
        prompt = ask.call_args.args[0]
        self.assertIn(f"<note>{self.note.body}</note>", prompt)
        self.assertIn("only the note", prompt)
        self.assertIn("What order?", prompt)
        self.assertContains(response, "&lt;script&gt;bad()&lt;/script&gt;")
        self.assertNotContains(response, "<script>bad()")

    @patch("notes.views.ask_ai", side_effect=ai.AIError("Please try again."))
    def test_question_error(self, ask):
        response = self.client.post(self.url("note_ask"), {"question": 'Why "lists"?'}, follow=True)
        self.assertContains(response, "Please try again.")
        self.assertContains(response, 'value="Why &quot;lists&quot;?"')


class TagTests(AITests):
    def test_practice_tags_are_saved_and_displayed(self):
        url = self.url("note_tags")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(ai.suggest_tags(self.note.body), ["practice", "mode"])
        response = self.client.post(url, follow=True)
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")
        self.assertContains(response, "practice, mode")
        self.api.assert_not_called()

    @override_settings(AI_PRACTICE_MODE=False)
    def test_structured_tags(self):
        self.messages.parse.return_value = SimpleNamespace(
            stop_reason="end_turn", parsed_output=ai.TagSuggestions(tags=["lists", "order"])
        )
        self.client.post(self.url("note_tags"))
        self.assertIs(self.messages.parse.call_args.kwargs["output_format"], ai.TagSuggestions)
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "lists, order")

    @override_settings(AI_PRACTICE_MODE=False)
    def test_missing_output_preserves_tags(self):
        self.note.tags = "original"
        self.note.save()
        self.messages.parse.return_value = SimpleNamespace(stop_reason="end_turn", parsed_output=None)
        response = self.client.post(self.url("note_tags"), follow=True)
        self.assertContains(response, "incomplete")
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "original")


@override_settings(AI_PRACTICE_MODE=False, AI_MODEL="gemma4:e2b")
class LocalOllamaTests(AITests):
    def setUp(self):
        super().setUp()
        endpoint = patch.dict("os.environ", ANTHROPIC_BASE_URL="http://localhost:11434/")
        endpoint.start()
        self.addCleanup(endpoint.stop)
        connection = patch("notes.ai.HTTPConnection")
        self.connection = connection.start().return_value
        self.addCleanup(connection.stop)
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.note.tags = "practice, mode"
        self.note.save()

    def test_local_phrase_can_span_separate_sentences(self):
        self.note.body = "The website is in progress. The first version is due on 20 March."
        self.note.save()
        self.assertIn("20 March", ai.search_notes("first version of the website"))
        self.assertEqual(ai.search_notes("first version of the book"), "No matching notes.")

    def test_valid_tags_replace_practice_tags(self):
        self.response.read.return_value = json.dumps({
            "done": True, "done_reason": "stop",
            "message": {"content": '{"tags":[" #Lists ", "lists", "", "order"]}'},
        })
        self.client.post(self.url("note_tags"))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "Lists, order")
        self.connection.request.assert_called_once()
        method, path, body, headers = self.connection.request.call_args.args
        self.assertEqual((method, path), ("POST", "/api/chat"))
        payload = json.loads(body)
        self.assertEqual(payload["format"], ai.TagSuggestions.model_json_schema())
        self.assertFalse(payload["think"])
        self.assertFalse(payload["stream"])
        self.api.assert_not_called()

    def test_invalid_or_truncated_tags_preserve_saved_values(self):
        for reason, content in [
            ("length", '{"tags":["lists"]}'), ("stop", "bad json"),
            ("stop", '{"tags":[]}'), ("stop", '{"tags":"lists"}'),
        ]:
            with self.subTest(content=content):
                self.response.read.return_value = json.dumps({
                    "done": True, "done_reason": reason, "message": {"content": content},
                })
                response = self.client.post(self.url("note_tags"), follow=True)
                self.assertContains(response, "Please try again.")
                self.note.refresh_from_db()
                self.assertEqual(self.note.tags, "practice, mode")
        self.api.assert_not_called()

    def test_local_connection_error_never_returns_placeholders(self):
        self.connection.request.side_effect = TimeoutError()
        with self.assertRaisesMessage(ai.AIError, "Could not reach Ollama"):
            ai.suggest_tags(self.note.body)

    def test_local_text_answers_and_search(self):
        result = SimpleNamespace(stop_reason="end_turn", content=[
            SimpleNamespace(type="text", text="<b>Ordered items</b>")
        ])
        self.messages.create.return_value = result
        runner = self.api.return_value.beta.messages.tool_runner
        runner.return_value.until_done.return_value = result
        for action, limit in [("note_summarize", 256), ("note_ask", 384), ("note_explain", 384)]:
            response = self.client.post(self.url(action), {"question": "How?"}, follow=True)
            self.assertContains(response, "&lt;b&gt;Ordered items&lt;/b&gt;")
            options = self.messages.create.call_args.kwargs
            self.assertEqual(options["thinking"], {"type": "disabled"})
            self.assertEqual(options["max_tokens"], limit)
        self.assertEqual(ai.ask_all_notes("How?"), "<b>Ordered items</b>")
        self.assertIn("search_notes", runner.call_args.kwargs["messages"][0]["content"])
        self.assertEqual(runner.call_args.kwargs["thinking"], {"type": "disabled"})


class AskNotesTests(AITests):
    def test_page_and_practice_answer(self):
        self.assertEqual(reverse("ask_notes"), "/ask/")
        self.assertContains(self.client.get("/ask/"), "csrfmiddlewaretoken")
        response = self.client.post("/ask/", {"question": "Who?"})
        self.assertContains(response, "Practice mode")
        self.api.assert_not_called()

    @patch("notes.views.ask_all_notes", return_value="<script>bad()</script>")
    def test_length_and_escaping(self, ask):
        for question in ("  ", "x" * 301):
            response = self.client.post("/ask/", {"question": question})
            self.assertContains(response, "1 to 300")
        ask.assert_not_called()
        question = "<b>" + "x" * 297
        response = self.client.post("/ask/", {"question": question})
        ask.assert_called_once_with(question)
        self.assertContains(response, "&lt;script&gt;")
        self.assertContains(response, "&lt;b&gt;")

    def test_search_is_read_only(self):
        Note.objects.create(title="Ordered", body="Keep LISTS here")
        before = list(Note.objects.values())
        result = ai.search_notes("lists")
        self.assertIn("Ordered\nKeep LISTS here", result)
        self.assertIn("Lists\nLists keep items in order.", result)
        self.assertIn("Ordered", ai.search_notes("ordered"))
        self.assertEqual(ai.search_notes("absent"), "No matching notes.")
        self.assertEqual(list(Note.objects.values()), before)

    def test_search_limit(self):
        for i in range(6):
            Note.objects.create(title=str(i), body="match")
        self.assertEqual(ai.search_notes("match").count("match"), 5)

    @override_settings(AI_PRACTICE_MODE=False, AI_MODEL="test-model")
    def test_runner_and_incomplete_answer(self):
        runner = self.api.return_value.beta.messages.tool_runner
        response = SimpleNamespace(stop_reason="end_turn", content=[
            SimpleNamespace(type="text", text="Sara")
        ])
        runner.return_value.until_done.return_value = response
        self.assertEqual(ai.ask_all_notes("Who?"), "Sara")
        self.assertEqual(runner.call_args.kwargs["max_iterations"], 5)
        self.assertIs(runner.call_args.kwargs["thread"], False)
        response.stop_reason = "tool_use"
        page = self.client.post("/ask/", {"question": "Who?"})
        self.assertContains(page, "incomplete")


class EvaluationTests(AITests):
    def test_practice_skips_evaluation(self):
        output = StringIO()
        call_command("check_ai", stdout=output)
        self.assertIn("configured real model", output.getvalue())
        self.assertNotIn("PASS", output.getvalue())
        self.api.assert_not_called()

    @override_settings(AI_PRACTICE_MODE=False)
    @patch("notes.management.commands.check_ai.ask_all_notes")
    def test_evaluation_results(self, ask):
        ask.side_effect = [
            "SARA", "20 March", "forget", "The notes do not say.", "Omar", ai.AIError("Busy")
        ]
        output = StringIO()
        call_command("check_ai", stdout=output)
        report = output.getvalue()
        self.assertIn("PASS Who", report)
        self.assertIn("FAIL Which", report)
        self.assertIn("Answer: forget", report)
        self.assertIn("Error: Busy", report)
        self.assertIn("Passed 4/6", report)


class ExplainTests(AITests):
    fixtures = ["sample_notes"]

    def test_practice_explanation_keeps_note(self):
        url = self.url("note_explain")
        self.assertEqual(url, f"/{self.note.pk}/explain/")
        before = Note.objects.values().get(pk=self.note.pk)
        response = self.client.post(url)
        self.assertContains(response, "Simple explanation")
        self.assertContains(response, "Practice mode")
        self.assertEqual(Note.objects.values().get(pk=self.note.pk), before)
        self.api.assert_not_called()

    @patch("notes.views.ask_ai", side_effect=ai.AIError("Please try again."))
    def test_post_only_and_errors(self, ask):
        url = self.url("note_explain")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post("/999/explain/").status_code, 404)
        ask.assert_not_called()
        self.assertContains(self.client.post(url, follow=True), "Please try again.")

    @patch("notes.views.ask_ai", return_value="<script>bad()</script>")
    def test_short_and_long_notes(self, ask):
        for body in ("Hi", "Long sentence. " * 1000):
            self.note.body = body
            self.note.save()
            response = self.client.post(self.url("note_explain"))
            prompt = ask.call_args.args[0]
            self.assertIn("10-year-old", prompt)
            self.assertIn(body, prompt)
            self.assertContains(response, "&lt;script&gt;")
            self.assertNotContains(response, "<script>")

    @patch("notes.views.ask_ai")
    def test_sample_explanations(self, ask):
        cases = [
            (1, "Use a key to find a value in a dictionary."),
            (2, "Django sends a 404 page when no URL matches."),
            (3, "Sara will design the home page. The first version is due on 20 March."),
        ]
        for pk, explanation in cases:
            with self.subTest(pk=pk):
                ask.return_value = explanation
                response = self.client.post(reverse("note_explain", args=[pk]))
                self.assertIn(Note.objects.get(pk=pk).body, ask.call_args.args[0])
                self.assertContains(response, explanation)
