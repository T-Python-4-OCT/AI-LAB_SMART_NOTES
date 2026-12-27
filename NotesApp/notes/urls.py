from django.urls import path

from . import views

urlpatterns = [
    path("", views.note_list, name="note_list"),
    path("new/", views.note_form, name="note_create"),
    path("ask/", views.ask_notes, name="ask_notes"),
    path("<int:pk>/", views.note_detail, name="note_detail"),
    path("<int:pk>/edit/", views.note_form, name="note_edit"),
    path("<int:pk>/delete/", views.note_delete, name="note_delete"),
    path("<int:pk>/summarize/", views.note_ai, {"action": "summary"}, name="note_summarize"),
    path("<int:pk>/tags/", views.note_ai, {"action": "tags"}, name="note_tags"),
    path("<int:pk>/ask/", views.note_ai, {"action": "ask"}, name="note_ask"),
    path("<int:pk>/quiz/", views.note_ai, {"action": "quiz"}, name="note_quiz"),
]
