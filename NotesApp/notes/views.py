import hashlib
from django.conf import settings
from django.contrib import messages
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .ai import StudyError, local, study
from .chatgpt import executable, make_prompt, parse_reply, run_codex
from .forms import NoteForm
from .models import Note


def mode():
    return "Claude" if settings.ANTHROPIC_API_KEY and settings.ANTHROPIC_MODEL else "Local"


def note_list(request):
    query = request.GET.get("q", "").strip()[:200]
    pinned = request.GET.get("filter") == "pinned"
    notes = Note.objects.order_by("-pinned", "-created_at", "-pk")
    if pinned:
        notes = notes.filter(pinned=True)
    if query:
        notes = notes.filter(Q(title__icontains=query) | Q(body__icontains=query))
    return render(request, "notes/note_list.html", {
        "notes": notes, "q": query, "pinned": pinned, "total": Note.objects.count(),
        "pin_count": Note.objects.filter(pinned=True).count(),
    })


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note, "mode": mode()})


def note_create(request, pk=None):
    note = get_object_or_404(Note, pk=pk) if pk else None
    form = NoteForm(request.POST if request.method == "POST" else None, instance=note)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        if form.has_changed():
            saved.summary = saved.summary_source = ""
            saved.tags = []
        saved.save()
        return redirect("note_detail", pk=saved.pk)
    return render(request, "notes/note_form.html", {"form": form, "note": note})


@require_POST
def pin(request, pk):
    if not Note.objects.filter(pk=pk).update(pinned=~F("pinned")):
        return redirect("note_list")
    return redirect("note_detail", pk=pk) if request.POST.get("detail") else redirect("note_list")


@require_POST
def assistant(request, pk):
    note = get_object_or_404(Note, pk=pk)
    action = request.POST.get("action")
    question = request.POST.get("question", "").strip()
    if action not in ("summary", "tags", "ask", "cards"):
        return redirect("note_detail", pk=pk)
    try:
        if action == "ask" and not 1 <= len(question) <= 500:
            raise StudyError("Enter a question of up to 500 characters.")
        result = study(action, note.body, question if action == "ask" else "")
        if action in ("summary", "tags"):
            fields = {action: result.value}
            if action == "summary":
                fields["summary_source"] = result.source
            if not Note.objects.filter(pk=pk, body=note.body).update(**fields):
                raise StudyError("This note changed. Try again.")
            return redirect("note_detail", pk=pk)
        return render(request, "notes/note_detail.html", {
            "note": note, "mode": result.source, "question": question,
            "cards" if action == "cards" else "answer": result.value,
        })
    except StudyError as exc:
        messages.error(request, str(exc))
        return redirect("note_detail", pk=pk)


def ask_library(request):
    question = request.POST.get("question", "").strip()
    result = None
    if request.method == "POST":
        try:
            if not 1 <= len(question) <= 500:
                raise StudyError("Enter a question of up to 500 characters.")
            result = study("search", question=question)
        except StudyError as exc:
            messages.error(request, str(exc))
    return render(request, "notes/ask.html", {"mode": mode(), "question": question, "result": result})


@require_POST
def chatgpt(request, pk=None):
    note = get_object_or_404(Note, pk=pk) if pk else None
    action = request.POST.get("action") if note else "search"
    question = request.POST.get("question", "").strip() if action in ("ask", "search") else ""
    back = redirect("note_detail", pk=pk) if note else redirect("ask_library")
    if action not in ("summary", "tags", "ask", "cards", "search") or (note and action == "search"):
        return back
    if action in ("ask", "search") and not 1 <= len(question) <= 500:
        messages.error(request, "Enter a question of up to 500 characters.")
        return back
    content = note.body if note else local("search", "", question)
    if not note and content == "No matching notes.":
        messages.error(request, "No matches. Include a keyword from your notes.")
        return back
    if len(content) > 16000:
        messages.error(request, "Shorten the note to 16,000 characters before using ChatGPT.")
        return back
    prompt = make_prompt(action, content, question)
    version = hashlib.sha256(prompt.encode()).hexdigest()
    operation = request.POST.get("operation", "preview")
    context = {
        "note": note, "action": action, "question": question, "prompt": prompt,
        "version": version, "has_cli": bool(executable()),
    }
    if operation in ("import", "codex"):
        if request.POST.get("version") != version:
            messages.error(request, "The source changed. Start again with the updated text.")
            return back
        try:
            if operation == "codex":
                if request.META.get("REMOTE_ADDR") not in ("127.0.0.1", "::1"):
                    raise StudyError("Codex is available only on this computer.")
                raw = run_codex(prompt)
            else:
                raw = request.POST.get("reply", "")
            value = parse_reply(action, raw)
            if action in ("summary", "tags"):
                fields = {action: value}
                if action == "summary":
                    fields["summary_source"] = "ChatGPT"
                if not Note.objects.filter(pk=pk, body=content).update(**fields):
                    raise StudyError("The note changed. Start again.")
                messages.success(request, "Saved to your note.")
                return back
            context["cards" if action == "cards" else "answer"] = value
        except StudyError as exc:
            messages.error(request, str(exc))
    return render(request, "notes/chatgpt.html", context)
