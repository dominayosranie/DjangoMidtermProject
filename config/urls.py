"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from core.views import home, facebook_login, facebook_callback, login_view, register, dashboard, logout_view, cipher_home, catfacts_page, catfacts_fact, send_cat_fact_email, restapi_page, jokes_page

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('allauth.urls')),
    path('', home, name='home'),
    path('login/', login_view, name='login'),
    path('register/', register, name='register'),
    path('dashboard/', dashboard, name='dashboard'),
    path('logout/', logout_view, name='logout'),
    path('cipher/', cipher_home, name='cipher_home'),
    path('catfacts/', catfacts_page, name='catfacts'),
    path('catfacts/fact/', catfacts_fact, name='catfacts_fact'),
    path('catfacts/send-email/', send_cat_fact_email, name='send_cat_fact_email'),
    path('restapi/', restapi_page, name='restapi'),
    path('jokes/', jokes_page, name='jokes'),
    path('api/', include('api.urls')),
    path('facebook-login/', facebook_login, name='facebook_login'),
    path('facebook-callback/', facebook_callback, name='facebook_callback'),
]
