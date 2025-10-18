from rest_framework import viewsets
from .models import CatFact, Joke
from .serializers import CatFactSerializer, JokeSerializer

class CatFactViewSet(viewsets.ModelViewSet):
    queryset = CatFact.objects.all()
    serializer_class = CatFactSerializer

class JokeViewSet(viewsets.ModelViewSet):
    queryset = Joke.objects.all()
    serializer_class = JokeSerializer
