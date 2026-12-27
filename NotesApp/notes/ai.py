import json

import openai
from django.conf import settings
from django.db.models import Q
from pydantic import BaseModel, ValidationError

from .models import Note

SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    try:
        client = openai.OpenAI()
        response = client.responses.create(
            model=settings.AI_MODEL,
            max_output_tokens=2000,
            reasoning={"effort": "low"},
            instructions=SYSTEM,
            input=prompt,
        )
    except openai.AuthenticationError:
        raise AIError("The API key is not correct. Check your .env file.")
    except openai.RateLimitError:
        raise AIError("Too many requests, or no credit left. Check your account and try again.")
    except openai.APIStatusError:
        raise AIError("The AI service has a problem. Try again later.")
    except openai.APIConnectionError:
        raise AIError("Cannot reach the AI service. Check your internet.")
    except openai.OpenAIError:
        raise AIError("The AI is not ready. Check the API key in your .env file.")

    print("Tokens in:", response.usage.input_tokens, "out:", response.usage.output_tokens)
    if response.status != "completed" or not response.output_text:
        raise AIError("The AI did not finish its answer. Try again.")
    return response.output_text


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    """Ask the AI for tags and return them as a Python list."""
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    try:
        client = openai.OpenAI()
        response = client.responses.parse(
            model=settings.AI_MODEL,
            max_output_tokens=2000,
            reasoning={"effort": "low"},
            input=f"Suggest 3 short tags for this note:\n\n{note_text}",
            text_format=TagList,
        )
    except (openai.OpenAIError, ValidationError):
        raise AIError("Could not get tags. Try again.")

    if response.status != "completed" or response.output_parsed is None:
        raise AIError("Could not get tags. Try again.")
    return response.output_parsed.tags


SEARCH_SYSTEM = """Answer questions about the user's notes.
Search the notes first, and use only what they say.
If the answer is not there, say "The notes do not say."
Use plain text and short sentences."""

# This describes search_notes to the AI. It is part of the prompt.
SEARCH_TOOL = {
    "type": "function",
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
        "additionalProperties": False,
    },
    "strict": True,
}


def search_notes(word):
    """Find notes that contain a word in the title or in the text."""
    print("The AI searched for:", word)
    notes = Note.objects.filter(Q(title__icontains=word) | Q(body__icontains=word))[:5]
    if not notes:
        return "No notes found. Try another word."
    return "\n\n".join(f"Title: {note.title}\n{note.body}" for note in notes)


def ask_all_notes(question):
    """Let the AI search the notes, then answer the question."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    conversation = [{"role": "user", "content": question}]
    try:
        client = openai.OpenAI()
        for step in range(5):  # stop after five calls, so one question stays cheap
            response = client.responses.create(
                model=settings.AI_MODEL,
                max_output_tokens=2000,
                reasoning={"effort": "low"},
                instructions=SEARCH_SYSTEM,
                tools=[SEARCH_TOOL],
                input=conversation,
            )
            calls = [item for item in response.output if item.type == "function_call"]
            if not calls:
                break

            # The AI asked for a search. Run it and send the result back.
            for call in calls:
                word = json.loads(call.arguments)["word"]
                conversation.append({
                    "type": "function_call",
                    "call_id": call.call_id,
                    "name": call.name,
                    "arguments": call.arguments,
                })
                conversation.append({
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": search_notes(word),
                })
    except (openai.OpenAIError, ValueError, KeyError):
        raise AIError("The AI could not search your notes. Try again.")

    if response.status != "completed" or not response.output_text:
        raise AIError("The AI did not finish its answer. Try again.")
    return response.output_text
