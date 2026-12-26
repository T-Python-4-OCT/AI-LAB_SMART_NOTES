"""Lesson 11. Run one question using the configured study provider."""
import os
import django


def setup():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()


def ask():
    from notes.ai import StudyError, study

    try:
        result = study("ask", "A Django view handles a request and returns a response.",
                       "What does a Django view do?")
    except StudyError as error:
        raise SystemExit(str(error)) from None
    print(f"{result.source} | {result.value}")
    print(f"Input tokens: {result.input_tokens}, output tokens: {result.output_tokens}")


if __name__ == "__main__":
    setup()
    ask()
