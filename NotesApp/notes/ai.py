"""All the AI code lives in this file. The views only call these functions."""

from contextlib import contextmanager

import anthropic
from anthropic import beta_tool
from django.conf import settings
from django.db.models import Q
from pydantic import BaseModel, ValidationError

from .models import Note
from .translations import text

SYSTEM = """You are a helpful study assistant. Use simple words and plain text.
Write in the same language as the note."""

NOTE_SYSTEM = """Answer the question about the user's note. Use only what the note says.
If the answer is not there, say that the note does not say.
Use plain text and short sentences. Answer in the language of the question."""

SEARCH_SYSTEM = """Answer questions about the user's notes.
Search the notes first, and use only what they say.
The search finds exact words, so try other words, or the language of the notes, if you find nothing.
If the answer is not there, say that the notes do not say.
Use plain text and short sentences. Answer in the language of the question."""


# ---------- Errors ----------

class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


@contextmanager
def friendly_errors():
    """Turn the technical errors inside a "with" block into an AIError."""
    try:
        yield
    except anthropic.AuthenticationError:
        raise AIError(text("error_bad_key"))
    except anthropic.RateLimitError:
        raise AIError(text("error_too_many"))
    except anthropic.APIStatusError as error:
        if "credit balance" in str(error):
            raise AIError(text("error_no_credits"))
        raise AIError(text("error_service"))
    except anthropic.APIConnectionError:
        raise AIError(text("error_internet"))
    except (anthropic.APIError, ValidationError):
        raise AIError(text("error_bad_answer"))
    except TypeError as error:
        # The library raises a TypeError when there is no API key at all.
        if "authentication method" in str(error):
            raise AIError(text("error_no_key"))
        raise


# ---------- Small helpers ----------

def get_client():
    """Connect to the AI. Wait 60 seconds at most, and retry once."""
    return anthropic.Anthropic(timeout=60, max_retries=1)


def check_finished(response):
    """"end_turn" means the AI finished its answer normally."""
    if response.stop_reason != "end_turn":
        raise AIError(text("error_not_finished"))


def get_text(response):
    """Join the text blocks of an answer, and skip the thinking blocks."""
    answer = ""
    for block in response.content:
        if block.type == "text":
            answer += block.text
    return answer.strip()


def ask_ai(prompt, system=SYSTEM, max_tokens=4000):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return text("practice_answer")

    with friendly_errors():
        response = get_client().messages.create(
            model=settings.AI_MODEL,
            max_tokens=max_tokens,
            output_config={"effort": "low"},
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    check_finished(response)
    return get_text(response)


def ask_ai_for_data(prompt, shape):
    """Like ask_ai, but the answer is a Python object with the given shape."""
    with friendly_errors():
        response = get_client().messages.parse(
            model=settings.AI_MODEL,
            max_tokens=4000,
            output_config={"effort": "low"},
            system=SYSTEM,
            messages=[{"role": "user", "content": prompt}],
            output_format=shape,
        )
    check_finished(response)
    return response.parsed_output


# ---------- Features for one note ----------

def summarize(note):
    return ask_ai(f"Summarize this note in 2 short sentences.\n\n{note.title}\n\n{note.body}")


def ask_about_note(note, question):
    prompt = f"<note>\n{note.title}\n\n{note.body}\n</note>\n\nQuestion: {question}"
    return ask_ai(prompt, system=NOTE_SYSTEM)


def translate(note):
    """Arabic becomes English. Any other language becomes Arabic."""
    prompt = (
        "Translate this note. If it is in Arabic, translate it to English. If not, translate it to Arabic. "
        f"Keep code and names of functions as they are.\n\n{note.title}\n\n{note.body}"
    )
    return ask_ai(prompt, system="You are a careful translator. Write only the translation, in plain text.", max_tokens=16000)


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note):
    """Return 3 tags as a Python list."""
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]
    prompt = f"Suggest 3 short tags for this note, in lower case, without #.\n\n{note.title}\n\n{note.body}"
    return ask_ai_for_data(prompt, TagList).tags


class QuizQuestion(BaseModel):
    question: str
    answer: str


class Quiz(BaseModel):
    questions: list[QuizQuestion]


def make_quiz(note):
    """Return 3 questions. Each one has a .question and an .answer."""
    if settings.AI_PRACTICE_MODE:
        return [QuizQuestion(question=text("practice_question"), answer=text("practice_answer"))]
    prompt = (
        "Write 3 short quiz questions, with short answers, to help a student remember this note. "
        f"Use only facts from the note.\n\n{note.title}\n\n{note.body}"
    )
    return ask_ai_for_data(prompt, Quiz).questions


# ---------- Ask all the notes ----------

@beta_tool
def search_notes(word: str) -> str:
    """Find notes that contain a word in the title or in the text.

    Args:
        word: One word to look for, for example "meeting".
    """
    notes = Note.objects.filter(Q(title__icontains=word) | Q(body__icontains=word))[:5]
    if not notes:
        return "No notes found. Try another word."
    return "\n\n".join(f"Title: {note.title}\n{note.body}" for note in notes)


def ask_all_notes(question):
    """Let the AI search the notes, then answer the question."""
    if settings.AI_PRACTICE_MODE:
        return text("practice_answer")

    with friendly_errors():
        # The runner calls the AI, runs search_notes when the AI asks for it,
        # sends the result back, and stops after 5 calls.
        runner = get_client().beta.messages.tool_runner(
            model=settings.AI_MODEL,
            max_tokens=4000,
            max_iterations=5,
            thread=False,
            output_config={"effort": "low"},
            system=SEARCH_SYSTEM,
            tools=[search_notes],
            messages=[{"role": "user", "content": question}],
        )
        response = runner.until_done()
    check_finished(response)
    return get_text(response)
