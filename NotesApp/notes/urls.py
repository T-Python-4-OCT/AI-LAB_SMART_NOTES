from django.urls import path

from . import views

urlpatterns = [
    path("", views.note_list, name="note_list"),
    path("new/", views.note_create, name="note_create"),
    path("about/", views.about, name="about"),
    path("ask/", views.ask_library, name="ask_library"),
    path("<int:pk>/", views.note_detail, name="note_detail"),
    path("<int:pk>/edit/", views.note_create, name="note_edit"),
    path("<int:pk>/delete/", views.note_delete, name="note_delete"),
    path("<int:pk>/pin/", views.pin, name="pin"),
    path("<int:pk>/study/", views.assistant, name="study"),
]
