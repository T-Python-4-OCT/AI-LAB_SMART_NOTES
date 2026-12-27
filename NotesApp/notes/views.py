import hashlib
import secrets

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from . import ai
from .forms import NoteForm, QuestionForm, QuizForm
from .models import Note


def note_list(request):
    notes = Note.objects.order_by("-created_at")
    query = request.GET.get("q", "").strip()
    if query:
        notes = notes.filter(Q(title__icontains=query) | Q(body__icontains=query))
    return render(request, "notes/note_list.html", {"notes": notes, "query": query})


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note, "form": QuestionForm()})


def note_create(request):
    if request.method == "POST":
        form = NoteForm(request.POST)
        if form.is_valid():
            note = form.save()
            messages.success(request, "Note created.")
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm()
    return render(request, "notes/note_form.html", {"form": form})


@require_http_methods(["GET", "POST"])
def note_edit(request, pk):
    note = get_object_or_404(Note, pk=pk)
    form = NoteForm(request.POST if request.method == "POST" else None, instance=note)
    if form.is_valid():
        if "body" in form.changed_data:
            note.summary = note.tags = ""
        form.save()
        messages.success(request, "Note updated.")
        return redirect("note_detail", pk=pk)
    return render(request, "notes/note_form.html", {"form": form})


@require_http_methods(["GET", "POST"])
def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        note.delete()
        messages.success(request, "Note deleted.")
        return redirect("note_list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})


@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.summary = ai.summarize(note.body, request.POST.get("style", "short"))
        note.save(update_fields=["summary"])
        messages.success(request, "Summary saved.")
    except ai.AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=pk)


@require_POST
def note_tags(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.tags = ", ".join(ai.suggest_tags(note.body))
        note.save(update_fields=["tags"])
        messages.success(request, "Tags saved.")
    except ai.AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=pk)


def answer_question(request, note=None):
    form = QuestionForm(request.POST if request.method == "POST" else None)
    answer = ""
    if form.is_valid():
        question = form.cleaned_data["question"]
        try:
            answer = ai.ask_note(note, question) if note else ai.ask_all_notes(question)
        except ai.AIError as error:
            messages.error(request, str(error))
    template = "notes/note_detail.html" if note else "notes/ask_notes.html"
    return render(request, template, {"note": note, "form": form, "answer": answer})


@require_POST
def note_ask(request, pk):
    return answer_question(request, get_object_or_404(Note, pk=pk))


@require_http_methods(["GET", "POST"])
def ask_notes(request):
    return answer_question(request)


@require_POST
def note_quiz(request, pk):
    note = get_object_or_404(Note, pk=pk)
    version = hashlib.sha256(note.body.encode()).hexdigest()
    context = {"note": note}
    if request.POST.get("action") not in (None, "grade"):
        messages.error(request, "Unknown quiz action.")
        return redirect("note_detail", pk=pk)
    if request.POST.get("action") == "grade":
        quiz = request.session.get("quiz")
        if (not quiz or quiz["pk"] != pk or quiz["version"] != version
                or request.POST.get("attempt") != quiz["attempt"]):
            messages.error(request, "That quiz is out of date. Start a new quiz.")
            return redirect("note_detail", pk=pk)
        form = QuizForm(quiz["questions"], request.POST)
        if form.is_valid():
            results = []
            for index, item in enumerate(quiz["questions"]):
                selected = form.cleaned_data[f"q{index}"]
                results.append({
                    "correct": selected == item["correct"],
                    "selected": item["choices"][selected],
                    "answer": item["choices"][item["correct"]],
                    "explanation": item["explanation"],
                })
            context["results"] = results
            context["score"] = sum(result["correct"] for result in results)
    else:
        try:
            questions = ai.generate_quiz(note.body)
        except ai.AIError as error:
            messages.error(request, str(error))
            return redirect("note_detail", pk=pk)
        quiz = {"pk": pk, "version": version, "questions": questions,
                "attempt": secrets.token_hex(12)}
        request.session["quiz"] = quiz
        form = QuizForm(questions)
    context.update(form=form, attempt=quiz["attempt"])
    return render(request, "notes/quiz.html", context)
