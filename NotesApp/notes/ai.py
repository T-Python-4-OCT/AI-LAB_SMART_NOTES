import os

from django.conf import settings
from google import genai
from google.genai import types


SYSTEM = "You are a helpful study assistant. Use simple words."


def ask_ai(prompt):

    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    client = genai.Client(
        api_key=os.getenv("GEMINI_API_KEY")
    )

    response = client.models.generate_content(
        model=settings.AI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM,
            max_output_tokens=2000
        )
    )

    return response.text