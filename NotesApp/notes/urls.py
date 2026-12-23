from django.urls import path
from django.views.generic import TemplateView

from . import views

urlpatterns = [
    path("", views.note_list, name="note_list"),
    path("new/", views.note_create, name="note_create"),
    path("about/", TemplateView.as_view(template_name="notes/about.html"), name="about"),
    path("ask/", views.ask_library, name="ask_library"),
    path("ask/chatgpt/", views.chatgpt, name="chatgpt_library"),
    path("<int:pk>/chatgpt/", views.chatgpt, name="chatgpt_note"),
    path("<int:pk>/", views.note_detail, name="note_detail"),
    path("<int:pk>/edit/", views.note_create, name="note_edit"),
    path("<int:pk>/pin/", views.pin, name="pin"),
    path("<int:pk>/study/", views.assistant, name="study"),
]
