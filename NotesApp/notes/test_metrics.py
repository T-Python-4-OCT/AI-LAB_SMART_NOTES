from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from google.genai import types

from .ai import AIError, summarize_note
from .metrics import estimate
from .models import AIUsage
from .search import ask_all_notes
from .test_search import call, reply


@override_settings(AI_PRACTICE_MODE=False)
class MetricsTests(TestCase):
    @patch("notes.ai.genai.Client")
    def test_command(self, client):
        out = StringIO()
        call_command("evaluate_ai", stdout=out)
        self.assertIn("5/5 passed", out.getvalue())
        self.assertEqual(AIUsage.objects.filter(practice=True, success=True).count(), 5)
        client.assert_not_called()
        self.assertContains(self.client.get("/insights/?mode=practice"), "N/A")
        self.assertContains(self.client.get("/insights/"), "No requests")

    @patch("notes.ai.os.getenv", return_value=None)
    def test_failure(self, _):
        with self.assertRaises(AIError):
            summarize_note("test")
        row = AIUsage.objects.get()
        self.assertFalse(row.success)
        self.assertIsNone(row.total_tokens)

    @override_settings(AI_INPUT_USD_PER_MILLION=None)
    def test_missing(self):
        self.assertIsNone(estimate(5, 6))
        self.assertIsNone(estimate(None, 1))

    @override_settings(AI_INPUT_USD_PER_MILLION="1", AI_OUTPUT_USD_PER_MILLION="2")
    @patch("notes.ai.os.getenv", return_value="mock")
    @patch("notes.ai.genai.Client")
    def test_aggregate(self, client, _):
        responses = [call(), reply(types.Part(text='{"answer":"Unknown","ids":[]}'))]
        for response in responses:
            response.usage_metadata = types.GenerateContentResponseUsageMetadata(
                prompt_token_count=10, candidates_token_count=5, total_token_count=15)
        client.return_value.models.generate_content.side_effect = responses
        ask_all_notes("olive")
        row = AIUsage.objects.get()
        self.assertEqual(row.total_tokens, 30)
        self.assertAlmostEqual(float(row.estimated_usd), 0.00004)
        self.assertFalse(row.practice)
        self.assertContains(self.client.get("/insights/"), "AI Search")
