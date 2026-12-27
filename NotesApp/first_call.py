"""Run one optional model experiment from the command line."""

import argparse
import os

import django
from django.conf import settings


def configure():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Allow one request with practice mode off")
    parser.add_argument("--model")
    parser.add_argument("--system", default="You are a friendly Python teacher. Use simple words.")
    parser.add_argument("--prompt", default="What is a dictionary? Answer in two sentences.")
    args = parser.parse_args()
    configure()
    from notes import ai

    if settings.AI_PRACTICE_MODE or not args.live:
        print("No request sent. Use --live with AI_PRACTICE_MODE=off to run this experiment.")
        return
    try:
        response = ai.request_message([{"role": "user", "content": args.prompt}],
                                      system=args.system, model=args.model)
        print(ai.get_text(response))
    except ai.AIError as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
