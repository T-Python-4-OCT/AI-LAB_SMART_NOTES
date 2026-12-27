from django.db import models


class Note(models.Model):
    owner = models.ForeignKey("auth.User", on_delete=models.PROTECT, null=True, blank=True)
    title = models.CharField(max_length=200)
    body = models.TextField()
    summary = models.TextField(blank=True, default="", editable=False)
    tags = models.JSONField(blank=True, default=list, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class UsageCounter(models.Model):
    scope = models.CharField(max_length=80, unique=True)
    used = models.PositiveIntegerField(default=0)
