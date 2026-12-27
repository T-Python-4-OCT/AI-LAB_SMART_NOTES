"""Lesson 18. Check answers against the bundled notes without querying user data."""

import json
import re
from time import perf_counter

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notes import ai
from notes.models import Note


# Collection questions have no hint about which note contains the answer.
CASES = [
    ("Who will design the home page?", "Sara"),
    ("When must the first version of the website be ready?", "20 March|March 20"),
    ("Which dictionary method returns None when a key is missing?", "get"),
    ("How much does the website cost?", re.escape(ai.MISSING)),
    ("Who will collect the photos?", "Lina"),
    ("What happens if no URL matches?", "404"),
]


class Command(BaseCommand):
    help = "Evaluate sample notes only. Live mode makes billable API calls."

    def add_arguments(self, parser):
        parser.add_argument("--quiz", action="store_true", help="Also check three quizzes.")
        parser.add_argument("--trace", action="store_true", help="Print sample search keywords.")
        parser.add_argument("--alternate", action="store_true", help="Try a different retrieval prompt.")

    def handle(self, *args, **options):
        fixture = settings.BASE_DIR / "notes" / "fixtures" / "sample_notes.json"
        rows = json.loads(fixture.read_text(encoding="utf-8"))
        samples = [Note(pk=row["pk"], **row["fields"]) for row in rows]
        mode = "Practice" if settings.AI_PRACTICE_MODE else settings.AI_MODEL
        self.stdout.write(f"{mode} mode, sample notes only")
        kwargs = {"notes": samples}
        if options["trace"]:
            kwargs["trace"] = lambda word: self.stdout.write(f"Search: {word}")
        if options["alternate"]:
            kwargs["instruction"] = "Search first with the most distinctive noun in the question."
        passed = 0
        for question, expected in CASES:
            start = perf_counter()
            try:
                answer, sources = ai.ask_notes(question, **kwargs)
            except ai.AIError as error:
                result = f"ERROR ({error})"
            else:
                match = re.search(rf"(?<!\w)(?:{expected})(?!\w)", answer, re.IGNORECASE)
                if match and (sources or answer == ai.MISSING):
                    result = "PASS"
                    passed += 1
                else:
                    result = f"FAIL (expected {expected}, received {answer})"
            self.stdout.write(f"{result} [{perf_counter() - start:.3f}s] {question}")

        total = len(CASES)
        if options["quiz"]:
            # Each sample quiz should cover its topic and contain three distinct pairs.
            topics = ["list|dictionary|key", "django|request|url", "website|sara|home page"]
            for note, topic in zip(samples, topics):
                total += 1
                try:
                    pairs = ai.quiz(note)
                    valid = (len(pairs) == 3 and len({q["question"] for q in pairs}) == 3
                             and all(q["answer"].strip() for q in pairs)
                             and re.search(topic, str(pairs), re.I))
                except ai.AIError as error:
                    valid, pairs = False, str(error)
                passed += int(bool(valid))
                self.stdout.write(f"{note.title}: " + ("PASS" if valid else f"FAIL {pairs}"))

        score = f"{passed} of {total} passed"
        if passed != total:
            raise CommandError(score)
        self.stdout.write(score)
