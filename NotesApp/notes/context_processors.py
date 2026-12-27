from .models import Note


def side_notes(request):
    """Give every page the newest notes, for the list in the side menu."""
    return {"side_notes": Note.objects.order_by("-created_at")[:12]}
