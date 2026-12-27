import openai
from django.conf import settings
from openai import OpenAI
from pydantic import BaseModel, ValidationError


class AIError(Exception):
    """The AI could not give an answer. The message is safe to show to the user."""


class TagList(BaseModel):
    """The shape of the answer we want from the AI: a list of words."""

    tags: list[str]


def call_openai(send):
    """Run send(client) and turn every OpenAI error into a clear AIError."""
    # The order matters: specific errors come first, the general one is last.
    try:
        response = send(OpenAI())
    except openai.AuthenticationError:
        raise AIError("The API key is not correct. Check your .env file.")
    except openai.RateLimitError:
        raise AIError("Too many requests, or no credits left. Try again later.")
    except openai.APIStatusError:
        raise AIError("The AI service has a problem. Try again later.")
    except openai.APIConnectionError:
        raise AIError("Cannot reach the AI service. Check your internet.")
    except openai.OpenAIError:
        raise AIError("The API key is missing. Check your .env file.")

    if response.status != "completed":
        raise AIError("The AI did not finish its answer. Try again.")
    return response


def ask_ai(prompt):
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    response = call_openai(
        lambda client: client.responses.create(
            model=settings.AI_MODEL,
            instructions="You are a helpful study assistant. Use simple words.",
            input=prompt,
        )
    )
    return response.output_text


def suggest_tags(note_text):
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    try:
        response = call_openai(
            lambda client: client.responses.parse(
                model=settings.AI_MODEL,
                instructions=(
                    "Suggest 3 short tags for the note. Each tag is one word. "
                    "Use the same language as the note. Write English tags in lowercase."
                ),
                input=f"<note>\n{note_text}\n</note>",
                text_format=TagList,
            )
        )
    except ValidationError:
        raise AIError("Could not get tags. Try again.")

    if not response.output_parsed or not response.output_parsed.tags:
        raise AIError("Could not get tags. Try again.")
    return response.output_parsed.tags
