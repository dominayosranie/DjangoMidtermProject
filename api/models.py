from django.db import models
from django.utils import timezone

class CatFact(models.Model):
    title = models.CharField(max_length=200)
    fact_text = models.TextField(default='')
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.title

class Joke(models.Model):
    title = models.CharField(max_length=200)
    joke_text = models.TextField(default='')
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.title