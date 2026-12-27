import openai
from django.conf import settings
from openai import OpenAI


class AIError(Exception):
    """The AI could not give an answer. The message is safe to show to the user."""


def ask_ai(prompt):
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    # The order matters: specific errors come first, the general one is last.
    try:
        client = OpenAI()
        response = client.responses.create(
            model=settings.AI_MODEL,
            instructions="You are a helpful study assistant. Use simple words.",
            input=prompt,
        )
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
    return response.output_text
