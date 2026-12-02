"""Rutas versionadas de la API de Minecraftdle."""

from django.urls import path

from . import api

urlpatterns = [
    path("v1/profile/", api.resolver_perfil, name="profile"),
    path("v1/candidates/<str:mode>/", api.buscar_candidatos, name="candidates"),
    path(
        "v1/daily/<str:mode>/<str:difficulty>/",
        api.obtener_estado_reto,
        name="daily-challenge",
    ),
    path(
        "v1/guess/<str:mode>/<str:difficulty>/",
        api.enviar_intento,
        name="guess",
    ),
    path("v1/recipes/<str:difficulty>/", api.obtener_reto_recetas, name="recipe-challenge"),
    path(
        "v1/recipes/<str:difficulty>/submit/",
        api.enviar_receta,
        name="recipe-submit",
    ),
]
