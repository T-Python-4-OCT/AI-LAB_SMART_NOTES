import anthropic
from django.conf import settings

SYSTEM = "You are a helpful study assistant. Use simple words."

PRACTICE_ANSWER = "Practice mode: the AI answer will appear here."


def ask_ai(prompt):
    """Send one prompt to the AI and return its answer as text."""
    if settings.AI_PRACTICE_MODE:
        return PRACTICE_ANSWER

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    response = client.messages.create(
        model=settings.AI_MODEL,
        max_tokens=2000,
        output_config={"effort": "low"},
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    return get_text(response)


def get_text(response):
    """Join the text blocks of an AI response into one string."""
    return "".join(block.text for block in response.content if block.type == "text")
