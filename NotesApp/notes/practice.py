"""Local previews for the course. These use excerpts and keywords, never an API."""

import re
from collections import Counter

from django.utils.text import Truncator

from .models import Note


_COMMON = set(
    "a about an and are as at be by can did do does for from had has have how i if in "
    "is it its me my of on or our that the their there they this to was we were "
    "what when where which who why will with you your happens".split()
)
_MISSING = "I couldn't find that information in the notes."


def _sentences(text):
    return re.split(r"(?<=[.!?؟])\s+|\n+", text.strip())


def _keywords(text):
    return [word for word in re.findall(r"\w+", text.casefold()) if word not in _COMMON]


def summarize(note):
    # Pick the opening sentence of each of the first two paragraphs.
    paragraphs = re.split(r"\n\s*\n", note.body.strip())
    excerpts = [_sentences(p)[0] for p in paragraphs[:2]]
    return Truncator(" ".join(excerpts)).chars(350)


def suggest_tags(note):
    # Give title words priority, then fill any gaps with frequent terms.
    counts = Counter(_keywords(note.body))
    candidates = _keywords(note.title) + [word for word, _ in counts.most_common()]
    tags = []
    for word in candidates:
        if 1 < len(word) <= 30 and word not in tags and not word.isnumeric():
            tags.append(word)
        if len(tags) == 3:
            break
    return tags or ["general"]


def quiz(note):
    """Hide a keyword in each sentence. Short notes get extra recall questions."""
    questions = []
    for sentence in _sentences(note.body):
        if sentence.endswith(("?", "؟")):
            continue
        sentence = Truncator(sentence).chars(260)
        words = [
            m for m in re.finditer(r"\w+", sentence) if m[0].casefold() not in _COMMON
        ]
        if not words:
            continue
        match = max(words, key=lambda m: len(m[0]))
        blank = sentence[:match.start()] + "____" + sentence[match.end():]
        item = {"question": f'Which word completes “{blank}”?', "answer": match[0]}
        if item not in questions:
            questions.append(item)
        if len(questions) == 3:
            return questions

    start = Truncator(note.body[:500]).words(6)
    count = len(note.body.split())
    questions.extend([
        {"question": "What is the title of the note?", "answer": note.title},
        {"question": "How does the note begin?", "answer": start},
        {"question": "How many words are in the note?", "answer": str(count)},
    ])
    return questions[:3]


def _find_answer(notes, question):
    """Return a direct quote from the strongest match, along with its source."""
    terms = set(_keywords(question))
    if not terms:
        return _MISSING, []

    best_score = 0
    best_sentence = ""
    sources = []
    for note in notes:
        for sentence in _sentences(note.body[:12_000]):
            score = len(terms.intersection(_keywords(sentence))) / len(terms)
            if score > best_score:
                best_score = score
                best_sentence = sentence
                sources = [note]

    # A weak keyword match or an unanswered question isn't evidence.
    if best_score < 2 / 3 or best_sentence.endswith(("?", "؟")):
        return _MISSING, []
    return Truncator(best_sentence).chars(500), sources


def ask_note(note, question):
    answer, _ = _find_answer([note], question)
    return answer


def ask_notes(question, *, notes=None):
    if notes is not None:
        return _find_answer(notes, question)
    notes = Note.objects.only("title", "body").order_by("-created_at", "-pk")
    return _find_answer(notes.iterator(), question)
