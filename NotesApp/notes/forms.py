from django import forms

from .models import Note


class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        fields = ["title", "body"]

    def save(self, commit=True):
        # A summary and tags describe one particular version of the note.
        if self.has_changed():
            self.instance.summary = ""
            self.instance.tags = []
        return super().save(commit=commit)


class QuestionForm(forms.Form):
    question = forms.CharField(
        max_length=300,
        error_messages={"required": "Enter a question about your notes."},
        widget=forms.TextInput(attrs={"placeholder": "Type your question…", "dir": "auto"}),
    )
