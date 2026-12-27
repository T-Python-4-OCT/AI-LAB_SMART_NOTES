from django import forms

from .models import Note


class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        fields = ["title", "body"]


class QuestionForm(forms.Form):
    question = forms.CharField(max_length=300, label="Your question")


class QuizForm(forms.Form):
    def __init__(self, questions, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for index, item in enumerate(questions):
            self.fields[f"q{index}"] = forms.TypedChoiceField(
                label=item["prompt"], choices=list(enumerate(item["choices"])),
                widget=forms.RadioSelect, coerce=int,
            )
