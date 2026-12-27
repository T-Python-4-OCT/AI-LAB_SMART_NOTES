from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import NoteForm
from .models import Note
from django.db.models import Q
from django.views.decorators.http import require_POST
from django.contrib import messages
from .ai import AIError, ask_ai, ask_all_notes, suggest_tags

def note_list(request):
    query = request.GET.get("q", "").strip()

    if query:
        notes = Note.objects.filter(
            Q(title__icontains=query) | Q(body__icontains=query)
        ).order_by("-created_at")
    else:
        notes = Note.objects.order_by("-created_at")

    return render(
        request,
        "notes/note_list.html",
        {"notes": notes, "query": query},
    )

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


@require_http_methods(["GET", "POST"])
def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        note.delete()
        return redirect("note_list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})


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

def ask_notes(request):
    question = request.POST.get("question", "").strip()[:300]
    answer = ""

    if question:
        try:
            answer = ask_all_notes(question)
        except AIError as error:
            messages.error(request, str(error))

    return render(
        request,
        "notes/ask_notes.html",
        {"question": question, "answer": answer}
    )

@require_POST
def note_quiz(request, pk):
    note = get_object_or_404(Note, pk=pk)

    prompt = f"""Create exactly 3 questions and answers
based only on the note below.
Use simple language.
Do not invent information.
Use plain text.
Number the questions from 1 to 3.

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
        {"note": note, "question": "Quiz Me", "answer": answer},
    )