import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from django.conf import settings
from pydantic import BaseModel, ValidationError

SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    """A problem we can explain to the user."""


def ask_ai(prompt):
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    data = {
        "model": settings.AI_MODEL,
        "max_tokens": 2000,
        "system": SYSTEM,
        "messages": [
            {"role": "user", "content": prompt}
        ],
    }

    request = Request(
        "http://localhost:11434/v1/messages",
        data=json.dumps(data).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=300) as response:
            result = json.load(response)

    except HTTPError as error:
        if error.code in (401, 403):
            raise AIError("AI service rejected the request.")

        if error.code == 429:
            raise AIError("Too many requests. Try again later.")

        raise AIError("The AI service has a problem. Try again later.")

    except URLError:
        raise AIError("Cannot reach Ollama. Make sure it is running.")

    except TimeoutError:
        raise AIError("The AI took too long. Try again.")

    except (ValueError, UnicodeError):
        raise AIError("The AI returned an invalid response.")

    if result.get("stop_reason") != "end_turn":
        raise AIError("The AI did not finish its answer. Try again.")

    text = get_text(result)

    if not text.strip():
        raise AIError("The AI returned an empty answer.")

    return text


def get_text(response):
    text = ""
    for block in response["content"]:
        if block["type"] == "text":
            text += block["text"]
    return text


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    """Ask the AI for tags and return them as a Python list."""

    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    data = {
        "model": settings.AI_MODEL,
        "messages": [
            {
                "role": "user",
                "content": f"Suggest exactly 3 tags for this note. Each tag must be a single lowercase word.\n\n{note_text}",
            }
        ],
        "format": TagList.model_json_schema(),
        "stream": False,
    }

    request = Request(
        "http://localhost:11434/api/chat",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=300) as response:
            result = json.load(response)

        if result.get("done_reason") != "stop":
            raise AIError("Could not get tags. Try again.")

        parsed = TagList.model_validate_json(
            result["message"]["content"]
        )

        return parsed.tags

    except (OSError, ValidationError, ValueError, KeyError, TypeError):
        raise AIError("Could not get tags. Try again.")