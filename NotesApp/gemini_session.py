"""Use a Gemini key for this local server process only."""
import os
import sys
from getpass import getpass

from django.core.management import call_command
from first_call import setup


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Open an interactive terminal to enter your key.")
    print("Use a free-tier project and practice notes only. Closing the server clears this session.")
    key = getpass("Gemini API key (hidden): ").strip()
    if not key:
        raise SystemExit("No key entered.")
    os.environ.update(AI_PROVIDER="gemini", AI_PRACTICE_MODE="off", GEMINI_API_KEY=key)
    setup()
    call_command("migrate", interactive=False)
    call_command("startnotes")


if __name__ == "__main__":
    main()
