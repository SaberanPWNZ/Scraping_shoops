from django.db import models


class ScrapingTask(models.Model):
    name = models.CharField(max_length=200)
    url = models.URLField()
    status = models.CharField(max_length=50, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
