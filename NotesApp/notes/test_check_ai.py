from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from . import ai


@override_settings(AI_PRACTICE_MODE=True, ANTHROPIC_API_KEY="")
class CheckAITests(SimpleTestCase):
    # SimpleTestCase forbids database access, even if the user has saved notes.
    def test_practice_evaluation_uses_only_unsaved_samples(self):
        output = StringIO()
        with patch("notes.ai.ask_notes", wraps=ai.ask_notes) as ask:
            call_command("check_ai", stdout=output)
        self.assertEqual(ask.call_count, 6)
        for call in ask.call_args_list:
            self.assertEqual(len(call.kwargs["notes"]), 3)
        report = output.getvalue()
        self.assertIn("Practice", report)
        self.assertIn("6 of 6 passed", report)
        self.assertEqual(report.count("s]"), 6)

    def test_quiz_evaluation(self):
        output = StringIO()
        call_command("check_ai", quiz=True, stdout=output)
        self.assertIn("9 of 9 passed", output.getvalue())

    @override_settings(AI_PRACTICE_MODE=False)
    @patch("notes.ai.ask_notes")
    def test_wrong_answers_and_provider_errors_fail_the_command(self, ask):
        ask.side_effect = [("Sara", [1]), ("wrong", []), ai.AIError("Try again."), ("Ten dollars.", []), ("wrong", []), ("4040", [2])]
        output = StringIO()
        with self.assertRaisesRegex(CommandError, "1 of 6 passed"):
            call_command("check_ai", stdout=output)
        report = output.getvalue()
        self.assertIn("Ten dollars.", report)
        self.assertIn("Try again.", report)
        self.assertEqual(report.count("FAIL"), 4)
