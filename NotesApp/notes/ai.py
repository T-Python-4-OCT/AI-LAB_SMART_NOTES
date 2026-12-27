import openai
from django.conf import settings

SYSTEM = "You are a helpful study assistant. Use simple words."


class AIError(Exception):
    """A problem we can explain to the user in one friendly sentence."""


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return "Practice mode: the AI answer will appear here."

    try:
        client = openai.OpenAI()
        response = client.responses.create(
            model=settings.AI_MODEL,
            max_output_tokens=2000,
            reasoning={"effort": "low"},
            instructions=SYSTEM,
            input=prompt,
        )
    except openai.AuthenticationError:
        raise AIError("The API key is not correct. Check your .env file.")
    except openai.RateLimitError:
        raise AIError("Too many requests, or no credit left. Check your account and try again.")
    except openai.APIStatusError:
        raise AIError("The AI service has a problem. Try again later.")
    except openai.APIConnectionError:
        raise AIError("Cannot reach the AI service. Check your internet.")
    except openai.OpenAIError:
        raise AIError("The AI is not ready. Check the API key in your .env file.")

    if response.status != "completed" or not response.output_text:
        raise AIError("The AI did not finish its answer. Try again.")
    return response.output_text
