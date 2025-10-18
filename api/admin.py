from django.contrib import admin
from .models import CatFact, Joke

@admin.register(CatFact)
class CatFactAdmin(admin.ModelAdmin):
    list_display = ['id', 'title']
    list_filter = ['title']
    search_fields = ['title']

@admin.register(Joke)
class JokeAdmin(admin.ModelAdmin):
    list_display = ['id', 'title']
    list_filter = ['title']
    search_fields = ['title']
