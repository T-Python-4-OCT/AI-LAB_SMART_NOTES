import os
import httpx2

from django.conf import settings
from google import genai
from google.genai import types, errors

from pydantic import BaseModel, ValidationError

SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    pass


def ask_ai(prompt):

    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise AIError("The API key is missing.")

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=30000)
        )

        response = client.models.generate_content(
            model=settings.AI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM,
                max_output_tokens=2000
            )
        )

    except errors.APIError as error:

        if error.code == 401 or "API_KEY_INVALID" in str(error):
            raise AIError("The API key is not correct. Check your .env file.")

        if error.code == 403:
            raise AIError("Access to the AI service is denied.")

        if error.code == 429:
            raise AIError("Too many requests. Wait a minute and try again.")

        raise AIError("The AI service has a problem. Try again later.")

    except httpx2.RequestError:
        raise AIError("Cannot reach the AI service. Check your internet.")

    if not response.candidates:
        raise AIError("The AI did not return an answer.")

    if response.candidates[0].finish_reason != types.FinishReason.STOP:
        raise AIError("The AI did not finish its answer. Try again.")

    if not response.text:
        raise AIError("The AI returned an empty answer.")

    return response.text


class TagList(BaseModel):
    tags: list[str]


def suggest_tags(note_text):
    if settings.AI_PRACTICE_MODE:
        return ["practice", "mode"]

    try:
        client = genai.Client(
            api_key=os.getenv("GEMINI_API_KEY"),
            http_options=types.HttpOptions(timeout=30000)
        )

        response = client.models.generate_content(
            model=settings.AI_MODEL,
            contents=f"Suggest 3 relevant tags. Each tag must be a single lowercase word without spaces or hyphens.\n\n{note_text}",
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=TagList,
                max_output_tokens=2000
            )
        )

        if not response.candidates or not response.text:
            raise AIError("Could not get tags. Try again.")

        if response.candidates[0].finish_reason != types.FinishReason.STOP:
            raise AIError("Could not get tags. Try again.")

        return TagList.model_validate_json(response.text).tags

    except (errors.APIError, ValidationError, httpx2.RequestError):
        raise AIError("Could not get tags. Try again.")