from django.db import models


class Note(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    pinned = models.BooleanField(default=False)
    summary = models.TextField(blank=True)
    tags = models.JSONField(default=list, blank=True)
    summary_source = models.CharField(max_length=16, blank=True)

    def __str__(self):
        return self.title
