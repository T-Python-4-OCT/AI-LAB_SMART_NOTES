from django.contrib import admin

from .forms import NoteForm
from .models import Note

@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    form = NoteForm
    fields = ["owner", "title", "body", "summary", "tags"]
    readonly_fields = ["summary", "tags"]
