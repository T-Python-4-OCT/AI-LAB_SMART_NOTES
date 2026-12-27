import anthropic
from django.conf import settings
from pydantic import BaseModel, ValidationError
from anthropic import beta_tool
from django.db.models import Q

from .models import Note

SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


def ask_ai(prompt):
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

    print("Tokens in:", response.usage.input_tokens, "out:", response.usage.output_tokens)
    
    if response.stop_reason != "end_turn":
        raise AIError("The AI did not finish its answer. Try again.")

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
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    prompt = f"""Suggest exactly 3 short tags for this note.
Each tag must be one word and lowercase.
Return only valid JSON in this format:
{{"tags": ["python", "coding", "learning"]}}

Do not include explanations or markdown.

<note>
{note_text}
</note>"""

    try:
        answer = ask_ai(prompt)
        result = TagList.model_validate_json(answer.strip())

        if len(result.tags) != 3:
            raise AIError("Could not get three tags. Try again.")

        return result.tags

    except ValidationError:
        raise AIError("Could not get tags. Try again.")
    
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

    return "\n\n".join(
        f"Title: {note.title}\n{note.body}" for note in notes
    )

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

def split_text(text, chunk_size=3000):
    chunks = []

    while len(text) > chunk_size:
        split_at = text.rfind(" ", 0, chunk_size)

        if split_at <= 0:
            split_at = chunk_size

        chunks.append(text[:split_at].strip())
        text = text[split_at:].strip()

    if text:
        chunks.append(text)

    return chunks

def summarize_note(text):
    chunks = split_text(text)

    if not chunks:
        raise AIError("The note is empty.")

    if len(chunks) == 1:
        return ask_ai(
            f"Summarize this note in 2 short sentences. "
            f"Use plain text.\n\n{text}"
        )

    summaries = []

    for chunk in chunks:
        prompt = (
            "Summarize this part in one short sentence. "
            "Keep the important information. Use plain text."
            f"\n\n{chunk}"
        )
        summaries.append(ask_ai(prompt))

    combined = "\n".join(summaries)

    return ask_ai(
        "Combine these summaries into 2 short sentences. "
        "Remove repeated information. Use plain text."
        f"\n\n{combined}"
    )