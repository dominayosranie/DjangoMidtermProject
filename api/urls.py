from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CatFactViewSet, JokeViewSet

router = DefaultRouter()
router.register(r'catfacts', CatFactViewSet)
router.register(r'jokes', JokeViewSet)

urlpatterns = [
    path('', include(router.urls)),
]
