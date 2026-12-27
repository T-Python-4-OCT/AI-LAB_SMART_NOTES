import json
import os

import anthropic
from anthropic import beta_tool
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from pydantic import BaseModel, ValidationError

from .models import AIUsage, Note


SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


def record_ai_call(user):
    if settings.AI_PRACTICE_MODE:
        return
    if not user.is_authenticated:
        raise AIError("Sign in before using AI features.")
    with transaction.atomic():
        usage, _ = AIUsage.objects.select_for_update().get_or_create(
            user=user,
            day=timezone.localdate(),
        )
        if usage.calls >= settings.AI_DAILY_LIMIT:
            raise AIError("You reached today's AI limit. Try again tomorrow.")
        usage.calls += 1
        usage.save(update_fields=["calls"])


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    try:
        client = anthropic.Anthropic()
        response = client.messages.create(
            model=settings.AI_MODEL,
            max_tokens=2000,
            output_config={"effort": "low"},
            system=SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.AuthenticationError:
        raise AIError("The API key is not correct. Check your .env file.")
    except anthropic.RateLimitError:
        raise AIError("Too many requests. Wait a minute and try again.")
    except anthropic.APIStatusError:
        raise AIError("The AI service has a problem. Try again later.")
    except anthropic.APIConnectionError:
        raise AIError("Cannot reach the AI service. Check your internet.")

    if response.stop_reason != "end_turn":
        raise AIError("The AI did not finish its answer. Try again.")

    print("Tokens in:", response.usage.input_tokens, "out:", response.usage.output_tokens)
    return get_text(response)


def get_text(response):
    text = ""
    for block in response.content:
        if block.type == "text":
            text += block.text
    return text


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    """Ask the AI for tags and return them as a Python list."""
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    base_url = os.getenv("ANTHROPIC_BASE_URL", "").lower().rstrip("/")
    if base_url in {"http://localhost:11434", "http://127.0.0.1:11434"}:
        prompt = f"""Suggest exactly 3 short, lowercase, one-word tags for this note.
Return only valid JSON with this shape, and no markdown:
{{"tags": ["tag1", "tag2", "tag3"]}}

<note>
{note_text}
</note>"""
        answer = ask_ai(prompt)
        answer = answer.strip()
        if answer.startswith("```"):
            answer = answer.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return TagList.model_validate_json(answer).tags
        except ValidationError:
            raise AIError("Could not get tags. Try again.")

    try:
        client = anthropic.Anthropic()
        response = client.messages.parse(
            model=settings.AI_MODEL,
            max_tokens=2000,
            output_config={"effort": "low"},
            messages=[{
                "role": "user",
                "content": f"Suggest 3 short tags for this note:\n\n{note_text}",
            }],
            output_format=TagList,
        )
    except (anthropic.APIError, ValidationError):
        raise AIError("Could not get tags. Try again.")

    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise AIError("Could not get tags. Try again.")

    return response.parsed_output.tags


SEARCH_SYSTEM = """Answer questions about the user's notes.
Search the notes first, and use only what they say.
If the answer is not there, say "The notes do not say."
Use plain text and short sentences."""


@beta_tool
def search_notes(word: str) -> str:
    """Find notes that contain a word in the title or in the text.

    Args:
        word: One word to look for, for example "meeting".
    """
    print("The AI searched for:", word)
    notes = Note.objects.filter(
        Q(title__icontains=word) | Q(body__icontains=word)
    )[:5]
    if not notes:
        return "No notes found. Try another word."
    return "\n\n".join(f"Title: {note.title}\n{note.body[:2000]}" for note in notes)


def ask_all_notes(question):
    """Let the AI search the notes, then answer the question."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    try:
        client = anthropic.Anthropic()
        runner = client.beta.messages.tool_runner(
            model=settings.AI_MODEL,
            max_tokens=2000,
            max_iterations=5,
            thread=False,
            output_config={"effort": "low"},
            system=SEARCH_SYSTEM,
            tools=[search_notes],
            messages=[{"role": "user", "content": question}],
        )
        response = runner.until_done()
    except anthropic.APIError:
        raise AIError("The AI could not search your notes. Try again.")

    if response.stop_reason != "end_turn":
        raise AIError("The AI did not finish its answer. Try again.")

    return get_text(response)
