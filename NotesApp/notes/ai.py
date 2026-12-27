"""Everything that talks to the AI lives in this file.

We use Groq (https://console.groq.com). Groq speaks the same language as the
OpenAI API, so we use the `openai` package and only change the address.
"""
import json

import openai
from django.conf import settings
from django.db.models import Q
from pydantic import BaseModel, ValidationError

from .models import Note

GROQ_URL = "https://api.groq.com/openai/v1"
SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


def get_client():
    # The key is read from the .env file (see config/settings.py).
    if not settings.GROQ_API_KEY:
        raise AIError("No API key found. Add GROQ_API_KEY to your .env file.")
    return openai.OpenAI(api_key=settings.GROQ_API_KEY, base_url=GROQ_URL)


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    try:
        response = get_client().chat.completions.create(
            model=settings.AI_MODEL,
            max_tokens=2000,
            messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": prompt},
            ],
        )
    except openai.AuthenticationError:
        raise AIError("The API key is not correct. Check your .env file.")
    except openai.RateLimitError:
        raise AIError("Too many requests. Wait a minute and try again.")
    except openai.APIStatusError:
        raise AIError("The AI service has a problem. Try again later.")
    except openai.APIConnectionError:
        raise AIError("Cannot reach the AI service. Check your internet.")
    except openai.OpenAIError:
        raise AIError("The AI is not set up correctly. Check your .env file.")

    print("Tokens in:", response.usage.prompt_tokens, "out:", response.usage.completion_tokens)

    choice = response.choices[0]
    if choice.finish_reason != "stop":
        raise AIError("The AI did not finish its answer. Try again.")

    return choice.message.content or ""


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    """Ask the AI for tags and return them as a Python list."""
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    prompt = (
        "Suggest 3 short tags for this note. "
        'Reply with JSON only, like this: {"tags": ["tag1", "tag2", "tag3"]}\n\n'
        f"{note_text}"
    )
    try:
        response = get_client().chat.completions.create(
            model=settings.AI_MODEL,
            max_tokens=2000,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )
        # Check the answer has the shape we expect: {"tags": [...]}
        tag_list = TagList.model_validate_json(response.choices[0].message.content or "")
    except (openai.OpenAIError, ValidationError):
        raise AIError("Could not get tags. Try again.")

    return tag_list.tags


SEARCH_SYSTEM = """Answer questions about the user's notes.
Search the notes first, and use only what they say.
If the answer is not there, say "The notes do not say."
Use plain text and short sentences."""


def search_notes(word):
    """Find notes that contain a word in the title or in the text."""
    print("The AI searched for:", word)
    notes = Note.objects.filter(Q(title__icontains=word) | Q(body__icontains=word))[:5]
    if not notes:
        return "No notes found. Try another word."
    return "\n\n".join(f"Title: {note.title}\n{note.body}" for note in notes)


# This tells the AI that it may call search_notes, and what to send it.
SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_notes",
        "description": "Find notes that contain a word in the title or in the text.",
        "parameters": {
            "type": "object",
            "properties": {
                "word": {
                    "type": "string",
                    "description": 'One word to look for, for example "meeting".',
                },
            },
            "required": ["word"],
        },
    },
}


def ask_all_notes(question):
    """Let the AI search the notes, then answer the question."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    messages = [
        {"role": "system", "content": SEARCH_SYSTEM},
        {"role": "user", "content": question},
    ]
    try:
        client = get_client()
        for _ in range(5):  # at most 5 rounds, so it can never loop forever
            response = client.chat.completions.create(
                model=settings.AI_MODEL,
                max_tokens=2000,
                tools=[SEARCH_TOOL],
                messages=messages,
            )
            message = response.choices[0].message

            if not message.tool_calls:  # no more searches: this is the answer
                if response.choices[0].finish_reason != "stop":
                    raise AIError("The AI did not finish its answer. Try again.")
                return message.content or ""

            # The AI asked us to search. Run our function and send back the result.
            messages.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [call.model_dump() for call in message.tool_calls],
            })
            for call in message.tool_calls:
                word = json.loads(call.function.arguments).get("word", "")
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": search_notes(word),
                })
    except (openai.OpenAIError, json.JSONDecodeError):
        raise AIError("The AI could not search your notes. Try again.")

    raise AIError("The AI searched too many times. Try a simpler question.")
