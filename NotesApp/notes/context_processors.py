from django.conf import settings


def ai_mode(request):
    labels = {"deepseek": "DeepSeek", "anthropic": "Claude"}
    return {
        "require_login": settings.REQUIRE_LOGIN,
        "practice_mode": settings.AI_PRACTICE_MODE,
        "ai_provider": labels.get(settings.AI_PROVIDER, "AI provider"),
    }
