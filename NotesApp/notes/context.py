from django.conf import settings


def ai_mode(request):
    return {
        "offline": settings.AI_PRACTICE_MODE,
        "study_actions": [
            ("simple", "Explain Simply", "book", "Unpack difficult terms in everyday language."),
            ("points", "Key Takeaways", "points", "Review the main ideas one at a time."),
            ("example", "Practical Example", "code", "See the idea in a scenario or code sample."),
        ],
    }
