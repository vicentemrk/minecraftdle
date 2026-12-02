"""Rutas raíz para administración, API y páginas del juego."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('game.urls')),
    path('', include('game.web_urls')),
]
