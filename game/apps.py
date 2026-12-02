"""Configuración de inicio para la aplicación del juego."""

from django.apps import AppConfig


class GameConfig(AppConfig):
    """Identifica la aplicación y el tipo de clave primaria predeterminado."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "game"
