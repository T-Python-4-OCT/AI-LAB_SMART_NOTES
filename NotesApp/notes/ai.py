import httpx2
from django.conf import settings
from django.db.models import Q
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from .models import Note

SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


def call_gemini(prompt, **options):
    """Send one prompt to Gemini. All AI features use this function."""
    if not settings.GEMINI_API_KEY:
        raise AIError("The API key is missing. Check your .env file.")

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.AI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(max_output_tokens=4000, **options),
        )
    except errors.APIError as error:
        # Gemini sends code 400 for a wrong key, so we also read the message.
        if error.code in (401, 403) or "api key" in str(error).lower():
            raise AIError("The API key is not correct. Check your .env file.")
        if error.code == 429:
            raise AIError("Too many requests. Wait a minute and try again.")
        raise AIError("The AI service has a problem. Try again later.")
    except httpx2.HTTPError:
        raise AIError("Cannot reach the AI service. Check your internet.")

    # STOP means the AI finished its answer normally.
    if not response.candidates or response.candidates[0].finish_reason != types.FinishReason.STOP:
        raise AIError("The AI did not finish its answer. Try again.")

    usage = response.usage_metadata
    if usage:
        print("Tokens in:", usage.prompt_token_count, "total:", usage.total_token_count)
    return response


def get_text(response):
    if not response.text:
        raise AIError("The AI did not finish its answer. Try again.")
    return response.text


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    return get_text(call_gemini(prompt, system_instruction=SYSTEM))


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    """Ask the AI for tags and return them as a Python list."""
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    prompt = (
        "Suggest 3 tags for this note. "
        f"Each tag must be one word, in lower case.\n\n{note_text}"
    )
    response = call_gemini(
        prompt,
        response_mime_type="application/json",
        response_schema=TagList,
    )
    if response.parsed is None:
        raise AIError("Could not get tags. Try again.")
    return response.parsed.tags


SEARCH_SYSTEM = """Answer questions about the user's notes.
Search the notes first, and use only what they say.
If the answer is not there, say "The notes do not say."
Use plain text and short sentences."""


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
    """Let the AI search the notes, then answer the question."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    # Gemini may ask for search_notes. The SDK runs it and sends the result back.
    response = call_gemini(
        question,
        system_instruction=SEARCH_SYSTEM,
        tools=[search_notes],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(maximum_remote_calls=5),
    )
    return get_text(response)


class QuizItem(BaseModel):
    question: str
    answer: str


class Quiz(BaseModel):
    items: list[QuizItem]


def make_quiz(note_text):
    """Ask the AI for three questions about the note, with answers."""
    if settings.AI_PRACTICE_MODE:
        return [QuizItem(question="Practice question?", answer="Practice answer.")]

    # A very long note costs more, so send only the first 5000 characters.
    prompt = f"""Write 3 short questions about the note below, with short answers.
Use only what the note says. Use plain text.

<note>
{note_text[:5000]}
</note>"""
    response = call_gemini(
        prompt,
        response_mime_type="application/json",
        response_schema=Quiz,
    )
    if response.parsed is None:
        raise AIError("Could not make a quiz. Try again.")
    return response.parsed.items
