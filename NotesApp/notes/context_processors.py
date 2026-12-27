from django.conf import settings


def ai_mode(request):
    return {"practice_mode": settings.AI_PRACTICE_MODE}
