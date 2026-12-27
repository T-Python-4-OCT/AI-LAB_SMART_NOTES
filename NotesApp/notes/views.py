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
def note_tasks(request, pk):
    note = get_object_or_404(Note, pk=pk)
    prompt = f"""Find the tasks in the note below.
Write one line for each task, like this:
- Name: task
If a task has no person, write "Someone" as the name.
If the note has a deadline, write it on the last line, like this:
Deadline: date
Use only the note. Do not add tasks that are not in it.
If the note has no tasks, say only "No tasks found."
Use plain text.

<note>
{note.body}
</note>"""
    tasks = ""
    try:
        tasks = ask_ai(prompt)
    except AIError as error:
        messages.error(request, str(error))
    return render(request, "notes/note_detail.html", {"note": note, "tasks": tasks})


def ask_notes(request):
    question = request.POST.get("question", "").strip()[:300]
    answer = ""
    if question:
        try:
            answer = ask_all_notes(question)
        except AIError as error:
            messages.error(request, str(error))
    return render(request, "notes/ask_notes.html", {"question": question, "answer": answer})
