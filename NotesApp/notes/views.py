from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .ai import AIError, ask_ai, ask_all_notes, suggest_tags
from .forms import NoteForm
from .models import Note


def note_list(request):
    notes = Note.objects.order_by("-created_at")
    query = request.GET.get("q", "").strip()
    if query:
        notes = notes.filter(Q(title__icontains=query) | Q(body__icontains=query))
    return render(request, "notes/note_list.html", {"notes": notes, "query": query})


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note})


def note_create(request):
    if request.method == "POST":
        form = NoteForm(request.POST)
        if form.is_valid():
            note = form.save()
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm()
    return render(request, "notes/note_form.html", {"form": form})


def note_edit(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        form = NoteForm(request.POST, instance=note)
        if form.is_valid():
            form.save()
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm(instance=note)
    return render(request, "notes/note_form.html", {"form": form})


def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        note.delete()
        return redirect("note_list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})


@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)
    prompt = f"Summarize this note in 2 short sentences. Use plain text.\n\n{note.body}"
    try:
        note.summary = ask_ai(prompt)
        note.save()
    except AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_ask(request, pk):
    note = get_object_or_404(Note, pk=pk)
    question = request.POST.get("question", "").strip()[:300]
    answer = ""
    if question:
        prompt = f"""Answer the question using only the note below.
If the answer is not in the note, say "The note does not say."
Use plain text.

<note>
{note.body}
</note>

Question: {question}"""
        try:
            answer = ask_ai(prompt)
        except AIError as error:
            messages.error(request, str(error))
    return render(
        request,
        "notes/note_detail.html",
        {"note": note, "question": question, "answer": answer},
    )


@require_POST
def note_tags(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        tags = suggest_tags(note.body)
        note.tags = ", ".join(tags)[:200]
        note.save()
    except AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_quiz(request, pk):
    note = get_object_or_404(Note, pk=pk)
    prompt = f"""Write 3 short quiz questions about the note below, with the answers.
Use only facts from the note. Put each answer on the line after its question.
Use plain text and simple words.

<note>
{note.body}
</note>"""
    answer = ""
    try:
        answer = ask_ai(prompt)
    except AIError as error:
        messages.error(request, str(error))
    return render(
        request,
        "notes/note_detail.html",
        {"note": note, "question": "Quiz", "answer": answer},
    )


# The languages in the Translate menu. Any other value is refused.
LANGUAGES = ["Arabic", "English", "French", "Spanish"]


@require_POST
def note_translate(request, pk):
    note = get_object_or_404(Note, pk=pk)
    language = request.POST.get("language", "")
    answer = ""
    if language in LANGUAGES:
        prompt = f"""Translate the note below into {language}.
Write only the translation. Use plain text.

<note>
{note.body}
</note>"""
        try:
            answer = ask_ai(prompt)
        except AIError as error:
            messages.error(request, str(error))
    else:
        messages.error(request, "Choose a language from the list.")
    return render(
        request,
        "notes/note_detail.html",
        {"note": note, "question": f"{language} translation", "answer": answer},
    )


def ask_notes(request):
    question = request.POST.get("question", "").strip()[:300]
    answer = ""
    if question:
        try:
            answer = ask_all_notes(question)
        except AIError as error:
            messages.error(request, str(error))
    return render(request, "notes/ask_notes.html", {"question": question, "answer": answer})
