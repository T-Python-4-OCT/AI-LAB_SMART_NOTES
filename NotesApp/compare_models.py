"""Lesson 12. Pass two model IDs from the same configured provider."""
import argparse
from django.test import override_settings
from first_call import ask, setup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=2)
    args = parser.parse_args()
    setup()
    from notes.ai import mode

    field = {"Gemini": "GEMINI_MODEL", "Claude": "ANTHROPIC_MODEL"}.get(mode())
    if not field or args.models[0] == args.models[1]:
        parser.error("Select a cloud provider, turn practice mode off and provide two different models.")
    for model in args.models:
        print(model)
        with override_settings(**{field: model}):
            ask()


if __name__ == "__main__":
    main()
