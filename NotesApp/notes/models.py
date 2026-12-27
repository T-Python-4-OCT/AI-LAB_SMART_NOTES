from django.db import models


class Note(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    summary = models.TextField(blank=True)
    tags = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

    def cover(self):
        """Every note is a book. This number (0 to 4) picks the colour of its cover."""
        return self.pk % 5

    def tag_list(self):
        """Turn "python, lists" into ["python", "lists"]."""
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]
