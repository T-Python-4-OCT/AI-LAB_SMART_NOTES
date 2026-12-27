import json
import os

import openai
from django.conf import settings
from django.db.models import Q
from pydantic import BaseModel, ValidationError

from .models import Note

SYSTEM = "You are a helpful study assistant. Use simple words."


IS_OPENAI = not os.getenv("OPENAI_BASE_URL")


class AIError(Exception):
    pass


def ask_openai(**request):
    if IS_OPENAI:
        request["store"] = False
        request["include"] = ["reasoning.encrypted_content"]

    try:
        client = openai.OpenAI()
        response = client.responses.parse(
            model=settings.AI_MODEL,
            max_output_tokens=4000,
            **request,
        )
    except openai.AuthenticationError:
        raise AIError("The API key is not correct. Check your .env file.")
    except openai.RateLimitError as error:
        if error.code == "insufficient_quota":
            raise AIError("Your OpenAI account has no credit.")
        raise AIError("Too many requests. Wait a minute and try again.")
    except openai.APIConnectionError:
        raise AIError("Cannot reach the AI service. Check your internet.")
    except openai.APIError:
        raise AIError("The AI service has a problem. Try again later.")
    except openai.OpenAIError:
        raise AIError("The API key is not correct. Check your .env file.")
    except ValidationError:
        raise AIError("The AI did not finish its answer. Try again.")

    print("Tokens in:", response.usage.input_tokens, "out:", response.usage.output_tokens)

    if response.status != "completed":
        raise AIError("The AI did not finish its answer. Try again.")
    return response


def ask_ai(prompt):
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    response = ask_openai(instructions=SYSTEM, input=prompt)
    if not response.output_text:
        raise AIError("The AI did not finish its answer. Try again.")
    return response.output_text


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    response = ask_openai(
        instructions=SYSTEM,
        input=f"Suggest 3 short tags for this note:\n\n{note_text}",
        text_format=TagList,
    )
    if response.output_parsed is None:
        raise AIError("Could not get tags. Try again.")
    return response.output_parsed.tags


SEARCH_SYSTEM = """Answer questions about the user's notes.
Search the notes first, and use only what they say.
If the answer is not there, say "The notes do not say."
Use plain text and short sentences."""


def search_notes(word):
    print("The AI searched for:", word)
    notes = Note.objects.filter(Q(title__icontains=word) | Q(body__icontains=word))[:5]
    if not notes:
        return "No notes found. Try another word."
    return "\n\n".join(f"Title: {note.title}\n{note.body}" for note in notes)


SEARCH_TOOL = {
    "type": "function",
    "name": "search_notes",
    "description": "Find notes that contain a word in the title or in the text.",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {
            "word": {"type": "string", "description": 'One word to look for, for example "meeting".'},
        },
        "required": ["word"],
        "additionalProperties": False,
    },
}


def ask_all_notes(question):
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    conversation = [{"role": "user", "content": question}]
    for turn in range(5):
        response = ask_openai(
            instructions=SEARCH_SYSTEM,
            input=conversation,
            tools=[SEARCH_TOOL],
        )
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            if response.output_text:
                return response.output_text
            break

        conversation += response.output if IS_OPENAI else calls
        for call in calls:
            word = json.loads(call.arguments)["word"]
            conversation.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": search_notes(word),
            })

    raise AIError("The AI could not search your notes. Try again.")
