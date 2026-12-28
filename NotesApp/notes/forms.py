from django import forms

from .models import Note


class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        # Tags are here so the user can fix tags the AI got wrong.
        fields = ["title", "body", "tags"]
        help_texts = {"tags": "Separate tags with commas."}
