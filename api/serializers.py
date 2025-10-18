from rest_framework import serializers
from .models import CatFact, Joke

class CatFactSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatFact
        fields = ['id', 'title', 'fact_text', 'created_at']

class JokeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Joke
        fields = ['id', 'title', 'joke_text', 'created_at']
