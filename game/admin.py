"""Registro de modelos del juego en el panel administrativo."""

from django.contrib import admin

from .models import DailyChallenge, DailyResult, Guess, Player

admin.site.register((Player, DailyChallenge, Guess, DailyResult))
