from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model

from .ai import AIError, suggest_tags
from .models import Note


@override_settings(SECURE_SSL_REDIRECT=False)
class NoteTests(TestCase):

    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(title="Shopping", body="Milk and bread")
        response = self.client.get(reverse("note_list"), {"q": "milk"})
        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")


    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester",
            password="test-password",
        )
        self.client.force_login(self.user)
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("note_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_list_page_shows_the_note(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Python lists")

    def test_detail_page_shows_the_body(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "A list keeps items in order.")
        self.assertContains(response, "return confirm(")

    def test_can_create_a_note(self):
        self.client.post(reverse("note_create"), {"title": "Django", "body": "A web framework."})
        self.assertTrue(Note.objects.filter(title="Django").exists())

    def test_can_edit_a_note(self):
        url = reverse("note_edit", args=[self.note.pk])
        response = self.client.post(
            url,
            {"title": "Updated title", "body": "Updated body."},
        )
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Updated title")
        self.assertEqual(self.note.body, "Updated body.")

    def test_get_delete_confirmation_does_not_delete_note(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Are you sure you want to delete")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_post_deletes_note_and_redirects_to_list(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))

        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    @override_settings(AI_PRACTICE_MODE=True)
    def test_summarize_saves_and_shows_practice_answer(self):
        response = self.client.post(reverse("note_summarize", args=[self.note.pk]))

        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Practice mode: the AI answer will appear here.")
        detail = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(detail, "AI summary:")
        self.assertContains(detail, "Practice mode: the AI answer will appear here.")

    def test_summarize_rejects_get_request(self):
        response = self.client.get(reverse("note_summarize", args=[self.note.pk]))

        self.assertEqual(response.status_code, 405)

    @patch("notes.views.ask_ai", side_effect=AIError("Cannot reach the AI service. Check your internet."))
    def test_summarize_shows_friendly_error(self, ask_ai):
        response = self.client.post(
            reverse("note_summarize", args=[self.note.pk]),
            follow=True,
        )

        self.assertContains(response, "Cannot reach the AI service. Check your internet.")
        ask_ai.assert_called_once()

    @patch("notes.views.ask_ai", return_value="In order.")
    def test_ask_sends_note_and_question_and_shows_answer(self, ask_ai):
        url = reverse("note_ask", args=[self.note.pk])
        detail = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(detail, f'action="{url}"')
        self.assertContains(detail, 'maxlength="300"')
        question = "How does a list keep items?"
        response = self.client.post(url, {"question": f"  {question}  "})

        ask_ai.assert_called_once()
        prompt = ask_ai.call_args.args[0]
        self.assertIn(f"<note>\n{self.note.body}\n</note>", prompt)
        self.assertIn("The note does not say.", prompt)
        self.assertTrue(prompt.endswith(f"Question: {question}"))
        self.assertContains(response, question)
        self.assertContains(response, "In order.")

    @patch("notes.views.ask_ai")
    def test_ask_skips_blank_questions_and_rejects_get(self, ask_ai):
        url = reverse("note_ask", args=[self.note.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, {"question": "   "})
        self.assertEqual(response.context["answer"], "")
        ask_ai.assert_not_called()

    @patch("notes.views.ask_ai", return_value="<b>Answer</b>")
    def test_ask_limits_question_and_escapes_answer(self, ask_ai):
        url = reverse("note_ask", args=[self.note.pk])
        response = self.client.post(url, {"question": "x" * 350})
        self.assertTrue(ask_ai.call_args.args[0].endswith("Question: " + "x" * 300))
        self.assertContains(response, "&lt;b&gt;Answer&lt;/b&gt;")

    @patch("notes.views.ask_ai", side_effect=AIError("Please try again."))
    def test_ask_shows_ai_error(self, ask_ai):
        url = reverse("note_ask", args=[self.note.pk])
        response = self.client.post(url, {"question": "What is a list?"})
        self.assertContains(response, "Please try again.")
        self.assertContains(response, "What is a list?")

    @override_settings(AI_PRACTICE_MODE=True)
    def test_suggest_tags_saves_and_shows_practice_tags(self):
        response = self.client.post(reverse("note_tags", args=[self.note.pk]))

        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")
        detail = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(detail, "practice, mode")

    @override_settings(AI_PRACTICE_MODE=False)
    @patch.dict("os.environ", {"ANTHROPIC_BASE_URL": "http://localhost:11434"})
    @patch("notes.ai.ask_ai", return_value='{"tags": ["python", "django", "urls"]}')
    def test_local_model_tags_are_parsed_from_json(self, ask_ai):
        tags = suggest_tags(self.note.body)

        self.assertEqual(tags, ["python", "django", "urls"])
        ask_ai.assert_called_once()

    @override_settings(AI_PRACTICE_MODE=False)
    @patch.dict("os.environ", {"ANTHROPIC_BASE_URL": "http://localhost:11434"})
    @patch("notes.ai.ask_ai", return_value="not valid JSON")
    def test_local_model_bad_tag_json_shows_ai_error(self, ask_ai):
        with self.assertRaises(AIError):
            suggest_tags(self.note.body)

    def test_suggest_tags_rejects_get(self):
        response = self.client.get(reverse("note_tags", args=[self.note.pk]))

        self.assertEqual(response.status_code, 405)

    @override_settings(AI_PRACTICE_MODE=True)
    def test_ask_notes_shows_practice_answer(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What is in my notes?"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ask my notes")
        self.assertContains(response, "Practice mode: the AI answer will appear here.")

    @patch("notes.views.ask_all_notes", return_value="The notes do not say.")
    def test_ask_notes_limits_question_and_shows_answer(self, ask_all_notes):
        question = "x" * 350
        response = self.client.post(reverse("ask_notes"), {"question": question})

        self.assertEqual(response.status_code, 200)
        ask_all_notes.assert_called_once_with("x" * 300)
        self.assertContains(response, "The notes do not say.")

    @patch("notes.views.ask_all_notes", side_effect=AIError("Try again later."))
    def test_ask_notes_shows_ai_error(self, ask_all_notes):
        response = self.client.post(reverse("ask_notes"), {"question": "Where is Sara?"})

        self.assertContains(response, "Try again later.")
        ask_all_notes.assert_called_once_with("Where is Sara?")

    def test_ask_notes_rejects_get_and_skips_blank_question(self):
        url = reverse("ask_notes")
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, {"question": "   "})
        self.assertEqual(response.context["answer"], "")


@override_settings(AI_PRACTICE_MODE=True, SECURE_SSL_REDIRECT=False)
class AIFeatureTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester",
            password="test-password",
        )
        self.client.force_login(self.user)
        self.note = Note.objects.create(
            title="Python lists",
            body="A list keeps items in order.",
        )

    def test_summarize_saves_the_answer(self):
        self.client.post(reverse("note_summarize", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_ask_all_notes_shows_the_answer(self):
        response = self.client.post(
            reverse("ask_notes"),
            {"question": "What is a list?"},
        )
        self.assertContains(response, "Practice mode")

    def test_note_detail_has_explain_button(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "Explain simply")

    def test_explain_uses_practice_mode_and_shows_answer(self):
        response = self.client.post(reverse("note_explain", args=[self.note.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "In simple words")
        self.assertContains(response, "Practice mode: the AI answer will appear here.")

    @patch("notes.views.ask_ai", return_value="A list is like an ordered row.")
    def test_explain_sends_note_text_and_shows_answer(self, ask_ai):
        response = self.client.post(reverse("note_explain", args=[self.note.pk]))
        prompt = ask_ai.call_args.args[0]
        self.assertIn("Explain this note to a 10-year-old.", prompt)
        self.assertIn(self.note.body, prompt)
        self.assertContains(response, "A list is like an ordered row.")

    @patch("notes.views.ask_ai")
    def test_explain_truncates_long_note_and_rejects_get(self, ask_ai):
        self.note.body = "a" * 13000
        self.note.save()
        url = reverse("note_explain", args=[self.note.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(ask_ai.call_args.args[0].endswith("a" * 12000))
        self.assertEqual(len(ask_ai.call_args.args[0].split("\n\n", 1)[1]), 12000)

    @patch("notes.views.ask_ai", side_effect=AIError("The AI service has a problem."))
    def test_explain_shows_ai_error(self, ask_ai):
        response = self.client.post(reverse("note_explain", args=[self.note.pk]))
        self.assertContains(response, "The AI service has a problem.")

    @override_settings(AI_PRACTICE_MODE=False, AI_DAILY_LIMIT=1)
    @patch("notes.views.ask_ai", return_value="First answer")
    def test_daily_ai_limit_blocks_extra_call(self, ask_ai):
        url = reverse("note_summarize", args=[self.note.pk])
        self.client.post(url)
        response = self.client.post(url, follow=True)
        ask_ai.assert_called_once()
        self.assertContains(response, "You reached today")
