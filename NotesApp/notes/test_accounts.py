from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from .models import Note


@override_settings(REQUIRE_LOGIN=True, AI_PRACTICE_MODE=True)
class AccountTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("reader")
        self.other = get_user_model().objects.create_user("writer")
        self.secret = Note.objects.create(owner=self.other, title="Private", body="The code is orange.")

    def test_unsigned_requests_redirect(self):
        for url in ["/", "/ask/", "/1/quiz/"]:
            self.assertEqual(self.client.post(url).status_code, 302)
        self.assertContains(self.client.get("/login/"), "Sign in")

    def test_ownership(self):
        self.client.force_login(self.user)
        self.client.post("/new/", {"title": "Mine", "body": "Public transport"})
        self.assertEqual(Note.objects.get(title="Mine").owner, self.user)
        self.assertNotContains(self.client.get("/"), "Private")
        for suffix in ["", "edit/", "delete/"]:
            self.assertEqual(self.client.get(f"/{self.secret.pk}/{suffix}").status_code, 404)
        for suffix in ["quiz/", "summarize/", "delete/"]:
            response = self.client.post(f"/{self.secret.pk}/{suffix}", {"confirm": "yes"})
            self.assertEqual(response.status_code, 404)
        response = self.client.post("/ask/", {"question": "What is the code?"})
        self.assertNotIn("orange", response.context["answer"])

    @override_settings(AI_PRACTICE_MODE=False, AI_DAILY_LIMIT=1, AI_MONTHLY_LIMIT=2)
    @patch("notes.ai.ask_notes", return_value=("OK", []))
    def test_limits(self, ask):
        self.client.force_login(self.user)
        data = {"question": "When?"}
        self.client.post("/ask/", data)
        self.assertContains(self.client.post("/ask/", data), "daily")
        self.client.force_login(self.other)
        self.client.post("/ask/", data)
        self.assertContains(self.client.post("/ask/", data), "monthly")
        self.assertEqual(ask.call_count, 2)
