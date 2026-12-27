from unittest.mock import patch

from django.test import Client, TestCase, override_settings

from .ai import AIError
from .models import Note
from .studio import ACTIONS, study


@override_settings(AI_PRACTICE_MODE=True)
class StudioTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Study", body="One. Two. One.", summary="Old")
        self.url = f"/{self.note.pk}/study/"

    @patch("notes.ai.genai.Client")
    def test_actions(self, client):
        for key, (label, _) in ACTIONS.items():
            response = self.client.post(self.url + key + "/")
            self.assertContains(response, label)
            self.assertTrue(response.context["items"])
        self.assertEqual(study(self.note.body, "points"), ["One", "Two"])
        self.note.refresh_from_db()
        self.assertEqual((self.note.body, self.note.summary), ("One. Two. One.", "Old"))
        client.assert_not_called()

    def test_protection(self):
        url = self.url + "points/"
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(url).status_code, 403)
        self.assertContains(self.client.post(self.url+"bad/", follow=True), "Choose a study")

    def test_bounds(self):
        self.assertEqual(study("A", "points"), ["A"])
        for body in [" ", "x"*20001]:
            with self.assertRaises(AIError):
                study(body, "example")

    @override_settings(AI_PRACTICE_MODE=False)
    @patch("notes.studio.generate_text")
    def test_validation(self, model):
        for value in ['{}', '{"points":["a"," A "]}', '{"points":[]}', 'bad']:
            model.return_value = value
            with self.assertRaises(AIError):
                study("A", "points")
        model.return_value = "<script>alert(1)</script>"
        self.assertContains(self.client.post(self.url+"simple/"), "&lt;script&gt;")
