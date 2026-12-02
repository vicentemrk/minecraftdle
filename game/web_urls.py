"""Rutas de las páginas HTML del juego."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.mostrar_inicio, name="home"),
]
