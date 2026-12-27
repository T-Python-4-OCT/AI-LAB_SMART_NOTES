from django.conf import settings
from django.db.models import Q
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from .models import Note

SYSTEM = "You are a helpful study assistant. Use simple words."
MAX_NOTE_CHARS = 4000
MAX_OUTPUT_TOKENS = 4000


class AIError(Exception):
    pass


def clip(text):
    return text[:MAX_NOTE_CHARS]


def explain(error):
    code = getattr(error, "code", None)
    if code == 429:
        return "Too many requests. Wait a minute and try again."
    if code in (401, 403) or "API key" in str(error):
        return "The API key is not correct. Check your .env file."
    if isinstance(code, int) and code >= 500:
        return "The AI service has a problem. Try again later."
    return "The AI could not answer. Try again."


def finished(response):
    if not response.candidates:
        return False
    reason = response.candidates[0].finish_reason
    return reason is None or reason.name == "STOP"


def call_ai(prompt, **options):
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        config = types.GenerateContentConfig(
            max_output_tokens=MAX_OUTPUT_TOKENS, **options
        )
        response = client.models.generate_content(
            model=settings.AI_MODEL, contents=prompt, config=config
        )
    except ValueError:
        raise AIError("The API key is missing. Check your .env file.")
    except errors.APIError as error:
        raise AIError(explain(error))
    except Exception:
        raise AIError("Cannot reach the AI service. Check your internet.")

    usage = response.usage_metadata
    if usage:
        print("Tokens in:", usage.prompt_token_count, "out:", usage.candidates_token_count)

    if not finished(response):
        raise AIError("The AI did not finish its answer. Try again.")

    return response


def ask_ai(prompt):
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    response = call_ai(prompt, system_instruction=SYSTEM)
    if not response.text:
        raise AIError("The AI did not finish its answer. Try again.")
    return response.text


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    response = call_ai(
        f"Suggest 3 short tags for this note:\n\n{note_text}",
        response_mime_type="application/json",
        response_schema=TagList,
    )

    try:
        return TagList.model_validate_json(response.text).tags
    except (ValidationError, TypeError):
        raise AIError("Could not get tags. Try again.")


class TitleList(BaseModel):
    titles: list[str]


def suggest_titles(note_text):
    if settings.AI_PRACTICE_MODE:
        return ["Practice title one", "Practice title two", "Practice title three"]

    prompt = f"""Suggest 3 better titles for the note below.
Each title must be short and clear, with at most 8 words.
Use only what the note says.

<note>
{note_text}
</note>"""

    response = call_ai(
        prompt,
        response_mime_type="application/json",
        response_schema=TitleList,
    )

    try:
        return TitleList.model_validate_json(response.text).titles[:3]
    except (ValidationError, TypeError):
        raise AIError("Could not get titles. Try again.")


SEARCH_SYSTEM = """Answer questions about the user's notes.
Always call the search_notes tool before you answer.
If the question is about a topic, search with one keyword from the topic.
If the question is general, for example "what notes did I write", search with an empty word to get the latest notes.
If a search finds nothing, try another keyword or an empty word.
Use only what the notes say.
If the answer is not there, say "The notes do not say."
Answer in the same language as the question.
Use plain text and short sentences."""


def search_notes(word: str) -> str:
    """Find notes that contain a word in the title or in the text.

    Args:
        word: One keyword to look for, for example "meeting". Use an empty text to get the latest notes.
    """
    word = word.strip()
    print("The AI searched for:", repr(word))
    notes = Note.objects.filter(
        Q(title__icontains=word) | Q(body__icontains=word)
    ).order_by("-created_at")[:5]
    if not notes:
        return "No notes found. Try another word or an empty word."
    return "\n\n".join(f"Title: {note.title}\n{clip(note.body)}" for note in notes)


def ask_all_notes(question):
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    response = call_ai(
        question,
        system_instruction=SEARCH_SYSTEM,
        tools=[search_notes],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(
            maximum_remote_calls=5
        ),
    )
    if not response.text:
        raise AIError("The AI did not finish its answer. Try again.")
    return response.text