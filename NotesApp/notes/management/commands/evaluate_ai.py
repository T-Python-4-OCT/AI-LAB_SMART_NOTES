from unittest.mock import patch

from django.core.management.base import BaseCommand
from django.test import override_settings

from notes.ai import AIError, ask_note, suggest_tags, summarize_note
from notes.models import AIUsage
from notes.search import ask_all_notes

BODY = "Python is a programming language. Sara teaches Python on Monday."
SAMPLE = {"id": 1, "title": "Python class", "excerpt": BODY}


def sample_search(query):
    return [SAMPLE] if any(t in query.lower() for t in ("python", "sara", "class", "teach")) else []


class Command(BaseCommand):
    help = "Evaluate against public sample text. Only --live contacts Gemini."

    def add_arguments(self, parser):
        parser.add_argument("--live", action="store_true")

    def handle(self, live, **options):
        cases = [
            ("Summary", lambda: summarize_note(BODY), "python" if live else "practice summary"),
            ("Question", lambda: ask_note(BODY, "Who teaches Python?"), "sara" if live else "practice answer"),
            ("Absent", lambda: ask_note(BODY, "What is the fee?"),
             "do not know|don't know|not mentioned|not specified|not provided" if live else "practice answer"),
            ("Tags", lambda: suggest_tags(BODY), "python"),
            ("Search", lambda: ask_all_notes("Who teaches Python?"), "sara"),
        ]
        passed = 0
        self.stdout.write("Live" if live else "Practice (stub checks only)")
        with override_settings(AI_PRACTICE_MODE=not live), patch("notes.search.search_notes", sample_search):
            for name, run, expected in cases:
                try:
                    actual = run()
                    answer = actual["answer"] if name == "Search" else str(actual)
                    ok = any(word in answer.lower() for word in expected.split("|"))
                    if name == "Search":
                        ok = ok and actual["sources"] == [SAMPLE]
                        expected += " + source 1 Python class"
                except AIError as exc:
                    actual, ok = str(exc), False
                row = AIUsage.objects.latest("pk")
                passed += ok
                status = "PASS" if ok else "FAIL"
                self.stdout.write(f"{name} {status} | actual {actual} | expected {expected} | "
                                  f"{row.duration_ms:.1f} ms | input {row.input_tokens} output {row.output_tokens}"
                                  .replace("None", "N/A"))
        self.stdout.write(f"{passed}/{len(cases)} passed. Keyword checks cannot guarantee semantic accuracy.")
