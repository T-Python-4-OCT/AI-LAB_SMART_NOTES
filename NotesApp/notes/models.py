from django.db import models


class Note(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    summary = models.TextField(blank=True)
    tags = models.CharField(max_length=200, blank=True)
    is_pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

    def tag_list(self):
        """Turn "python, lists" into ["python", "lists"] for the templates."""
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]
