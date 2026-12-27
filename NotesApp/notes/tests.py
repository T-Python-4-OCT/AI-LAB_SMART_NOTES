from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from . import ai
from .models import Note
from .translations import TEXTS

PRACTICE_ANSWER = TEXTS["en"]["practice_answer"]


class NoteTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_list_page_shows_the_note(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Python lists")

    def test_detail_page_shows_the_body(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "A list keeps items in order.")

    def test_can_create_a_note(self):
        self.client.post(reverse("note_create"), {"title": "Django", "body": "A web framework."})
        self.assertTrue(Note.objects.filter(title="Django").exists())

    def test_search_finds_a_word_in_the_title(self):
        Note.objects.create(title="Shopping", body="Milk and bread.")
        response = self.client.get(reverse("note_list"), {"q": "python"})
        self.assertContains(response, "Python lists")
        self.assertNotContains(response, "Shopping")

    def test_search_finds_a_word_in_the_body(self):
        Note.objects.create(title="Shopping", body="Milk and bread.")
        response = self.client.get(reverse("note_list"), {"q": "milk"})
        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")

    def test_search_with_no_match_shows_a_message(self):
        response = self.client.get(reverse("note_list"), {"q": "zebra"})
        self.assertContains(response, "No notes found.")

    def test_edit_page_shows_the_old_text(self):
        response = self.client.get(reverse("note_edit", args=[self.note.pk]))
        self.assertContains(response, "A list keeps items in order.")

    def test_can_edit_a_note(self):
        self.client.post(reverse("note_edit", args=[self.note.pk]), {"title": "New title", "body": "New body."})
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "New title")
        self.assertEqual(self.note.body, "New body.")
        self.assertEqual(Note.objects.count(), 1)

    def test_edit_with_an_empty_title_changes_nothing(self):
        self.client.post(reverse("note_edit", args=[self.note.pk]), {"title": "", "body": "New body."})
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Python lists")

    def test_delete_page_asks_first(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertContains(response, "Delete this note?")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_delete_button_deletes_the_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    def test_a_new_text_clears_the_old_summary(self):
        self.note.summary = "Old summary."
        self.note.save()
        self.client.post(reverse("note_edit", args=[self.note.pk]), {"title": "Python lists", "body": "New body."})
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "")


@override_settings(AI_PRACTICE_MODE=True)
class AIFeatureTests(TestCase):
    """Practice mode is on, so these tests never call the real AI."""

    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def post(self, name, data=None):
        return self.client.post(reverse(name, args=[self.note.pk]), data, follow=True)

    def test_summary_is_saved_and_shown(self):
        response = self.post("note_summarize")
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, PRACTICE_ANSWER)
        self.assertContains(response, PRACTICE_ANSWER)

    def test_tags_are_saved_and_shown(self):
        self.post("note_tags")
        self.note.refresh_from_db()
        self.assertEqual(self.note.tag_list(), ["practice", "mode"])
        self.assertContains(self.client.get(reverse("note_list")), "practice")

    def test_ask_about_a_note(self):
        response = self.post("note_ask", {"question": "What is a list?"})
        self.assertContains(response, "What is a list?")
        self.assertContains(response, PRACTICE_ANSWER)

    def test_translation_is_shown(self):
        self.assertContains(self.post("note_translate"), PRACTICE_ANSWER)

    def test_quiz_shows_a_question(self):
        self.assertContains(self.post("note_quiz"), "Practice question?")

    def test_ask_all_notes(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What is a list?"})
        self.assertContains(response, PRACTICE_ANSWER)

    def test_an_empty_question_does_not_call_the_ai(self):
        with patch("notes.views.ask_all_notes") as fake:
            self.client.post(reverse("ask_notes"), {"question": "   "})
        fake.assert_not_called()

    def test_opening_an_ai_link_does_nothing(self):
        response = self.client.get(reverse("note_summarize", args=[self.note.pk]))
        self.assertEqual(response.status_code, 405)

    def test_search_tool_finds_the_note(self):
        self.assertIn("Python lists", ai.search_notes("order"))
        self.assertIn("No notes found", ai.search_notes("zebra"))


class AIErrorTests(TestCase):
    """When the AI fails, the user sees a friendly sentence."""

    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list.", summary="Old summary.")

    def test_every_ai_page_shows_the_message(self):
        pages = [
            ("summarize", "note_summarize", [self.note.pk]),
            ("suggest_tags", "note_tags", [self.note.pk]),
            ("ask_about_note", "note_ask", [self.note.pk]),
            ("translate", "note_translate", [self.note.pk]),
            ("make_quiz", "note_quiz", [self.note.pk]),
            ("ask_all_notes", "ask_notes", []),
        ]
        for function, url_name, args in pages:
            with self.subTest(url_name), patch(f"notes.views.{function}", side_effect=ai.AIError("Try again later.")):
                response = self.client.post(reverse(url_name, args=args), {"question": "Why?"}, follow=True)
                self.assertContains(response, "Try again later.")
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Old summary.")

    @override_settings(AI_PRACTICE_MODE=False)
    def test_missing_key_has_its_own_message(self):
        missing_key = TypeError("Could not resolve authentication method.")
        with patch("notes.ai.get_client") as get_client:
            get_client.return_value.messages.create.side_effect = missing_key
            with self.assertRaisesMessage(ai.AIError, "There is no API key"):
                ai.summarize(self.note)


class LanguageTests(TestCase):
    def test_both_languages_have_the_same_texts(self):
        self.assertEqual(TEXTS["en"].keys(), TEXTS["ar"].keys())

    def test_the_site_starts_in_english(self):
        self.assertContains(self.client.get(reverse("note_list")), 'lang="en" dir="ltr"')

    def test_the_language_button_switches_to_arabic(self):
        response = self.client.post(reverse("set_language"), {"language": "ar", "next": "/"}, follow=True)
        self.assertContains(response, 'lang="ar" dir="rtl"')
        self.assertContains(response, TEXTS["ar"]["my_library"])

    def test_messages_are_in_arabic_too(self):
        self.client.post(reverse("set_language"), {"language": "ar", "next": "/"})
        response = self.client.post(reverse("note_create"), {"title": "", "body": "x"})
        self.assertContains(response, "هذا الحقل مطلوب")
