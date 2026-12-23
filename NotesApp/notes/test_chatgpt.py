from subprocess import CompletedProcess
from unittest.mock import patch

from django.test import TestCase

from .ai import StudyError
from .chatgpt import run_codex
from .models import Note


class ChatGPTTests(TestCase):
    fixtures = ["sample_notes"]
    path = "/1/chatgpt/"

    def submit(self, action, reply, question=""):
        data = {"action": action, "question": question}
        preview = self.client.post(self.path, data)
        data.update(version=preview.context["version"], operation="import", reply=reply)
        return self.client.post(self.path, data, follow=True)

    def test_summary(self):
        page = self.submit("summary", "Lists preserve order.")
        self.assertContains(page, "Lists preserve order.")
        self.assertEqual(Note.objects.get(pk=1).summary_source, "ChatGPT")

    def test_tags(self):
        self.submit("tags", '```json\n["Python", "Lists", "Lists"]\n```')
        self.assertEqual(Note.objects.get(pk=1).tags, ["Python", "Lists"])

    def test_invalid_tags(self):
        self.assertContains(self.submit("tags", "[1]"), "Check the response format")
        self.assertEqual(Note.objects.get(pk=1).tags, [])

    def test_cards(self):
        page = self.submit("cards", '[{"question":"Index?","answer":"Zero"}]')
        self.assertContains(page, "Zero")

    def test_question(self):
        page = self.submit("ask", "<script>bad()</script>", "What is a list?")
        self.assertContains(page, "&lt;script&gt;bad()")

    def test_stale_reply(self):
        data = {"action": "summary"}
        version = self.client.post(self.path, data).context["version"]
        Note.objects.filter(pk=1).update(body="New text")
        data.update(version=version, operation="import", reply="Old summary")
        self.client.post(self.path, data)
        self.assertFalse(Note.objects.get(pk=1).summary)

    def test_library_preview(self):
        page = self.client.post("/ask/chatgpt/", {"question": "Sara"})
        self.assertIn("Sara", page.context["prompt"])
        self.assertNotIn("Python lists", page.context["prompt"])

    @patch("notes.views.run_codex")
    def test_remote_codex_refused(self, run):
        data = {"action": "summary"}
        version = self.client.post(self.path, data).context["version"]
        data.update(version=version, operation="codex")
        self.client.post(self.path, data, REMOTE_ADDR="192.0.2.1")
        run.assert_not_called()

    @patch("notes.chatgpt.executable", return_value="codex.exe")
    @patch("notes.chatgpt.subprocess.run")
    def test_no_api_billing(self, run, binary):
        run.return_value = CompletedProcess([], 0, "", "Logged in using an API key")
        with self.assertRaises(StudyError):
            run_codex("test")
        self.assertEqual(run.call_count, 1)

    @patch("notes.chatgpt.executable", return_value="codex.exe")
    @patch("notes.chatgpt.subprocess.run")
    def test_cli_prompt_sent_as_stdin(self, run, binary):
        run.side_effect = [
            CompletedProcess([], 0, "", "Logged in using ChatGPT"),
            CompletedProcess([], 0, "Answer", ""),
        ]
        self.assertEqual(run_codex("study material"), "Answer")
        self.assertEqual(run.call_args.kwargs["input"], "study material")
        self.assertNotIn("study material", run.call_args.args[0])
        self.assertNotIn("OPENAI_API_KEY", run.call_args.kwargs["env"])
