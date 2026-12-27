from django.db import models


class Note(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    summary = models.TextField(blank=True)
    tags = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def tag_list(self):
        return [tag.strip() for tag in self.tags.split(",") if tag.strip()]

    def __str__(self):
        return self.title


class AIUsage(models.Model):
    feature = models.CharField(max_length=48)
    model = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    practice = models.BooleanField()
    success = models.BooleanField(default=False)
    duration_ms = models.FloatField()
    input_tokens = models.PositiveIntegerField(null=True)
    output_tokens = models.PositiveIntegerField(null=True)
    total_tokens = models.PositiveIntegerField(null=True)
    estimated_usd = models.DecimalField(max_digits=20, decimal_places=10, null=True)
