"""Vistas HTML de la interfaz web."""

from django.shortcuts import render


def mostrar_inicio(request):
    """Muestra la aplicación de Minecraftdle."""
    return render(request, "game/index.html")
