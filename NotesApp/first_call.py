"""Lesson 11. Run python first_call.py for a safe sample question."""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from notes import ai
from notes.models import Note


def example():
    return ai.ask_note(Note(title="Workshop", body="The workshop starts at noon."),
                       "When does the workshop start?")


if __name__ == "__main__":
    try:
        print(example())
    except ai.AIError as error:
        raise SystemExit(str(error))
