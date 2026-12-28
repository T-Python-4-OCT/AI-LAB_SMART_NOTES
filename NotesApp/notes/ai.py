import os

import anthropic
from anthropic import beta_tool
from django.conf import settings
from django.db.models import Q
from pydantic import BaseModel, ValidationError

from .models import Note

SYSTEM = "You are a helpful study assistant. Use simple words."

PRACTICE_ANSWER = "Practice mode: the AI answer will appear here."


class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


OPENROUTER_BASE_URL = "https://openrouter.ai/api"


def read_key(name):
    """Return the key from the environment, or "" when it is empty or a placeholder."""
    key = os.getenv(name, "").strip()
    if key.startswith("paste-your-"):
        return ""
    return key


def get_client():
    """Return an AI client, or raise AIError when no key is set.

    OPENROUTER_API_KEY: an OpenRouter key. The same Anthropic SDK talks to
    OpenRouter's Claude-compatible address, so the rest of the code does not change.
    ANTHROPIC_API_KEY: a Claude Console key (the course's default).
    """
    openrouter_key = read_key("OPENROUTER_API_KEY")
    if openrouter_key:
        return anthropic.Anthropic(auth_token=openrouter_key, base_url=OPENROUTER_BASE_URL)
    if read_key("ANTHROPIC_API_KEY"):
        return anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    raise AIError("No API key found. Add your key to the .env file.")


def friendly_error(error):
    """Turn an SDK error into an AIError with a sentence for the user."""
    # The order matters: the specific errors come before APIStatusError.
    if isinstance(error, anthropic.AuthenticationError):
        return AIError("The API key is not correct. Check your .env file.")
    if isinstance(error, anthropic.RateLimitError):
        return AIError("Too many requests. Wait a minute and try again.")
    if isinstance(error, anthropic.NotFoundError):
        return AIError("The AI model was not found. Check AI_MODEL in your .env file.")
    if isinstance(error, anthropic.APIStatusError) and error.status_code == 402:
        return AIError("Your AI account does not have enough credit. Add credit and try again.")
    if isinstance(error, anthropic.BadRequestError):
        return AIError("The AI service did not accept the request. Check your API credit balance.")
    if isinstance(error, anthropic.APIStatusError):
        return AIError("The AI service has a problem. Try again later.")
    if isinstance(error, anthropic.APIConnectionError):
        return AIError("Cannot reach the AI service. Check your internet.")
    return AIError("Something went wrong with the AI. Try again.")


def check_finished(response):
    """Raise AIError when the AI did not give a full, normal answer."""
    if response.stop_reason == "refusal":
        raise AIError("The AI could not answer this request. Try with different text.")
    if response.stop_reason != "end_turn":
        raise AIError("The AI did not finish its answer. Try again.")


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return PRACTICE_ANSWER

    client = get_client()
    try:
        response = client.messages.create(
            model=settings.AI_MODEL,
            max_tokens=2000,
            output_config={"effort": "low"},
            system=SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.APIError as error:
        raise friendly_error(error) from error

    check_finished(response)
    answer = get_text(response).strip()
    if not answer:
        raise AIError("The AI sent an empty answer. Try again.")
    return answer


def get_text(response):
    """Join the text blocks of an AI response into one string."""
    return "".join(block.text for block in response.content if block.type == "text")


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    """Ask the AI for tags and return them as a Python list."""
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    client = get_client()
    try:
        response = client.messages.parse(
            model=settings.AI_MODEL,
            max_tokens=2000,
            output_config={"effort": "low"},
            messages=[
                {"role": "user", "content": f"Suggest 3 short tags for this note:\n\n{note_text}"}
            ],
            output_format=TagList,
        )
    except ValidationError as error:
        raise AIError("Could not get tags. Try again.") from error
    except anthropic.APIError as error:
        raise friendly_error(error) from error

    check_finished(response)
    if response.parsed_output is None:
        raise AIError("Could not get tags. Try again.")

    # Clean the list: no empty tags, no repeats, at most 5.
    tags = []
    for tag in response.parsed_output.tags:
        tag = tag.strip().lower()
        if tag and tag not in tags:
            tags.append(tag)
    if not tags:
        raise AIError("Could not get tags. Try again.")
    return tags[:5]


SEARCH_SYSTEM = """Answer questions about the user's notes.
Search the notes first, and use only what they say.
Search with one short word at a time, and try a few words if the first finds nothing.
The notes may be in another language than the question (often English),
so also search with words in that language.
If the answer is not there, say "The notes do not say."
Use plain text and short sentences.
Answer in the same language as the question."""


@beta_tool
def search_notes(word: str) -> str:
    """Find notes that contain a word in the title or in the text.

    Args:
        word: One word to look for, for example "meeting".
    """
    print("The AI searched for:", word)
    notes = Note.objects.filter(Q(title__icontains=word) | Q(body__icontains=word))[:5]
    if not notes:
        return "No notes found. Try another word."
    return "\n\n".join(f"Title: {note.title}\n{note.body}" for note in notes)


def ask_all_notes(question):
    """Let the AI search all notes with a tool, then answer the question."""
    if settings.AI_PRACTICE_MODE:
        return PRACTICE_ANSWER

    client = get_client()
    try:
        runner = client.beta.messages.tool_runner(
            model=settings.AI_MODEL,
            max_tokens=2000,
            max_iterations=5,  # at most 5 calls to the AI for one question
            thread=False,  # send the whole conversation each time (works with local models too)
            output_config={"effort": "low"},
            system=SEARCH_SYSTEM,
            tools=[search_notes],
            messages=[{"role": "user", "content": question}],
        )
        response = runner.until_done()
    except anthropic.APIError as error:
        raise friendly_error(error) from error

    check_finished(response)
    answer = get_text(response).strip()
    if not answer:
        raise AIError("The AI sent an empty answer. Try again.")
    return answer
