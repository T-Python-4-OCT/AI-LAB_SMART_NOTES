from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .ai import AIError, ask_all_notes, search_notes
from .models import Note


class NoteTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_list_page_shows_the_note(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Python lists")

    def test_search_matches_title(self):
        response = self.client.get(reverse("note_list"), {"q": "Python"})
        self.assertContains(response, "Python lists")

    def test_search_matches_body(self):
        response = self.client.get(reverse("note_list"), {"q": "order"})
        self.assertContains(response, "Python lists")

    def test_search_body_excludes_nonmatching_note(self):
        Note.objects.create(title="Unrelated note", body="This talks about Django.")
        response = self.client.get(reverse("note_list"), {"q": "order"})
        self.assertContains(response, "Python lists")
        self.assertNotContains(response, "Unrelated note")

    def test_empty_search_shows_all_notes(self):
        Note.objects.create(title="Django", body="A web framework.")
        response = self.client.get(reverse("note_list"), {"q": ""})
        self.assertContains(response, "Python lists")
        self.assertContains(response, "Django")

    def test_search_without_results_shows_empty_message(self):
        response = self.client.get(reverse("note_list"), {"q": "no matching note"})
        self.assertContains(response, "No notes found.")

    def test_detail_page_shows_the_body(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "A list keeps items in order.")

    def test_can_create_a_note(self):
        self.client.post(reverse("note_create"), {"title": "Django", "body": "A web framework."})
        self.assertTrue(Note.objects.filter(title="Django").exists())

    def test_can_edit_a_note(self):
        url = reverse("note_edit", args=[self.note.pk])
        self.assertContains(self.client.get(url), "Edit note")
        response = self.client.post(url, {"title": "Python tuples", "body": "A tuple cannot change."})
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Python tuples")
        self.assertEqual(self.note.body, "A tuple cannot change.")
        self.assertEqual(Note.objects.count(), 1)

    def test_delete_page_get_does_not_delete(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertContains(response, "Python lists")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_delete_post_deletes_the_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    @override_settings(AI_PRACTICE_MODE=True)
    def test_summarize_saves_and_shows_the_summary(self):
        response = self.client.post(reverse("note_summarize", args=[self.note.pk]), follow=True)
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]) + "?summary=1")
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Practice mode: the AI answer will appear here.")
        self.assertContains(response, self.note.summary)

    @override_settings(AI_PRACTICE_MODE=True)
    def test_summary_shows_only_after_pressing_summarize(self):
        self.note.summary = "Old summary"
        self.note.save()
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertNotContains(response, "Old summary")
        response = self.client.post(reverse("note_summarize", args=[self.note.pk]), follow=True)
        self.assertContains(response, "Practice mode: the AI answer will appear here.")

    @patch("notes.views.ask_ai")
    def test_saved_summary_link_shows_the_summary_without_the_ai(self, mock_ask_ai):
        url = reverse("note_detail", args=[self.note.pk])
        self.assertNotContains(self.client.get(url), "Show saved summary")

        self.note.summary = "Old summary"
        self.note.save()
        response = self.client.get(url)
        self.assertContains(response, f'href="{url}?summary=1">Show saved summary</a>')
        self.assertNotContains(response, "Old summary")

        response = self.client.get(url + "?summary=1")
        self.assertContains(response, "Old summary")
        self.assertNotContains(response, "Show saved summary")
        mock_ask_ai.assert_not_called()

    @patch("notes.views.ask_ai", side_effect=AIError("The AI service has a problem. Try again later."))
    def test_summarize_error_shows_message_and_keeps_old_summary(self, mock_ask_ai):
        self.note.summary = "Old summary"
        self.note.save()
        response = self.client.post(reverse("note_summarize", args=[self.note.pk]), follow=True)
        mock_ask_ai.assert_called_once()
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "The AI service has a problem. Try again later.")
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Old summary")

    @override_settings(AI_PRACTICE_MODE=True)
    def test_suggest_tags_saves_and_shows_the_tags(self):
        response = self.client.post(reverse("note_tags", args=[self.note.pk]), follow=True)
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")
        for page in (response, self.client.get(reverse("note_list"))):
            self.assertContains(page, '<span class="tag" dir="auto">practice</span>', html=True)
            self.assertContains(page, '<span class="tag" dir="auto">mode</span>', html=True)

    @patch("notes.views.suggest_tags", side_effect=AIError("Could not get tags. Try again."))
    def test_suggest_tags_error_shows_message_and_keeps_old_tags(self, mock_suggest_tags):
        self.note.tags = "python, lists"
        self.note.save()
        response = self.client.post(reverse("note_tags", args=[self.note.pk]), follow=True)
        mock_suggest_tags.assert_called_once()
        self.assertContains(response, "Could not get tags. Try again.")
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "python, lists")

    @override_settings(AI_PRACTICE_MODE=True)
    def test_ask_shows_the_question_and_answer(self):
        response = self.client.post(
            reverse("note_ask", args=[self.note.pk]), {"question": "What does a list keep?"}
        )
        self.assertContains(response, "What does a list keep?")
        self.assertContains(response, "Practice mode: the AI answer will appear here.")

    def translate(self, language):
        return self.client.post(
            reverse("note_translate", args=[self.note.pk]), {"language": language}, follow=True
        )

    @override_settings(AI_PRACTICE_MODE=True)
    def test_translate_shows_the_translation_and_keeps_the_note(self):
        before = Note.objects.values().get(pk=self.note.pk)
        response = self.translate("fr")
        self.assertContains(
            response,
            '<div class="ai-box" lang="fr" dir="auto">'
            "<p>Practice mode: the AI answer will appear here.</p></div>",
            html=True,
        )
        self.assertContains(
            response, '<option value="fr" lang="fr" selected>Français</option>', html=True
        )
        self.assertEqual(Note.objects.values().get(pk=self.note.pk), before)

    @patch("notes.views.ask_ai")
    def test_translate_rejects_a_language_not_in_the_list(self, mock_ask_ai):
        for language in ("de", "", "French"):
            response = self.translate(language)
            self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
            self.assertContains(response, "Choose a language from the list.")
        mock_ask_ai.assert_not_called()

    @patch("notes.views.ask_ai", return_value="Traduction")
    def test_translate_rejects_a_long_note(self, mock_ask_ai):
        self.note.body = "a" * 5001
        self.note.save()
        response = self.translate("fr")
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "This note is too long to translate.")
        mock_ask_ai.assert_not_called()

        self.note.body = "a" * 5000
        self.note.save()
        self.assertContains(self.translate("fr"), "Traduction")

    @patch("notes.views.ask_ai", side_effect=AIError("The AI service has a problem. Try again later."))
    def test_translate_error_shows_the_message(self, mock_ask_ai):
        response = self.translate("ar")
        mock_ask_ai.assert_called_once()
        self.assertContains(response, "The AI service has a problem. Try again later.")
        self.assertNotContains(response, "ai-box")

    def test_ask_notes_page_opens(self):
        response = self.client.get(reverse("ask_notes"))
        self.assertContains(response, "<h1 class=\"page-title\">Ask my notes</h1>", html=True)

    @override_settings(AI_PRACTICE_MODE=True)
    def test_ask_notes_shows_the_question_and_answer(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What keeps items?"})
        self.assertContains(response, "What keeps items?")
        self.assertContains(response, "Practice mode: the AI answer will appear here.")

    @patch("builtins.print")
    def test_search_notes_finds_the_right_note(self, mock_print):
        Note.objects.create(title="Django", body="A web framework.")
        result = search_notes("ORDER")
        self.assertIn("Python lists", result)
        self.assertIn("A list keeps items in order.", result)
        self.assertNotIn("Django", result)
        mock_print.assert_called_once_with("The AI searched for: ORDER")

    @patch("builtins.print")
    def test_search_notes_without_results_returns_a_message(self, mock_print):
        for word in ("banana", "", "  "):
            self.assertEqual(search_notes(word), "No notes found. Try another word.")

    @override_settings(AI_PRACTICE_MODE=False)
    @patch("builtins.print")
    @patch("notes.ai.OpenAI")
    def test_ask_all_notes_runs_the_search_and_returns_the_answer(self, mock_openai, mock_print):
        tool_call = SimpleNamespace(
            type="function_call", name="search_notes", call_id="call_1", arguments='{"word": "list"}'
        )
        usage = SimpleNamespace(input_tokens=120, output_tokens=15)
        mock_create = mock_openai.return_value.responses.create
        mock_create.side_effect = [
            SimpleNamespace(status="completed", output=[tool_call], output_text="", usage=usage),
            SimpleNamespace(
                status="completed", output=[], output_text="A list keeps items.", usage=usage
            ),
        ]
        self.assertEqual(ask_all_notes("What is a list?"), "A list keeps items.")
        self.assertEqual(mock_create.call_count, 2)
        mock_print.assert_called_with("Tokens in: 120 out: 15")
        question, sent_tool_call, search_result = mock_create.call_args.kwargs["input"]
        self.assertEqual(sent_tool_call, tool_call)
        self.assertEqual(search_result["type"], "function_call_output")
        self.assertEqual(search_result["call_id"], "call_1")
        self.assertIn("A list keeps items in order.", search_result["output"])


@override_settings(AI_PRACTICE_MODE=False)
@patch("notes.management.commands.check_ai.ask_all_notes")
class CheckAITests(SimpleTestCase):
    good_answers = [
        "sara will design it.",
        "It must be ready by March 20.",
        "The get() method.",
        "The notes do not say.",
    ]

    def run_check(self):
        output = StringIO()
        call_command("check_ai", stdout=output)
        return output.getvalue()

    def test_right_answers_pass(self, mock_ask):
        mock_ask.side_effect = self.good_answers
        output = self.run_check()
        self.assertEqual(output.count("PASS"), 4)
        self.assertNotIn("FAIL", output)
        self.assertTrue(output.endswith("4 of 4 passed\n"))

    def test_wrong_answer_fails_and_shows_the_answer(self, mock_ask):
        mock_ask.side_effect = ["Omar will design it."] + self.good_answers[1:]
        output = self.run_check()
        self.assertIn("FAIL: Who will design the home page?", output)
        self.assertIn("Omar will design it.", output)
        self.assertTrue(output.endswith("3 of 4 passed\n"))

    def test_error_does_not_stop_the_other_questions(self, mock_ask):
        mock_ask.side_effect = [AIError("Cannot reach the AI service.")] + self.good_answers[1:]
        output = self.run_check()
        self.assertEqual(mock_ask.call_count, 4)
        self.assertIn("FAIL: Who will design the home page?", output)
        self.assertIn("Cannot reach the AI service.", output)
        self.assertTrue(output.endswith("3 of 4 passed\n"))

    @override_settings(AI_PRACTICE_MODE=True)
    def test_practice_mode_stops_the_check(self, mock_ask):
        output = self.run_check()
        mock_ask.assert_not_called()
        self.assertIn("AI_PRACTICE_MODE=off", output)
        self.assertNotIn("passed", output)
