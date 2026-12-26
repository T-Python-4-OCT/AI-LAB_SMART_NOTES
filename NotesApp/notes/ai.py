import json
from urllib.request import Request, urlopen

from django.conf import settings

SYSTEM = "You are a helpful study assistant. Use simple words."


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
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

    with urlopen(request, timeout=300) as response:
        return get_text(json.load(response))


def get_text(response):
    text = ""
    for block in response["content"]:
        if block["type"] == "text":
            text += block["text"]
    return text