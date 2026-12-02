"""Endpoints HTTP para perfil, adivinanzas y retos de recetas."""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .catalog import CatalogUnavailable, cargar_catalogo
from .models import DailyChallenge
from .recipe_game import obtener_reto_diario_recetas, validar_envio_cuadricula
from .serializers import (
    GuessSubmissionSerializer,
    NicknameSerializer,
    RecipeSubmissionSerializer,
)
from .services import (
    buscar_perfil_minecraft,
    evaluar_intento,
    obtener_objetivo_diario,
    validar_nickname,
)


@api_view(["POST"])
def resolver_perfil(request):
    """Resuelve un perfil público para mostrar su avatar sin crear cuenta."""
    serializer = NicknameSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    nickname = serializer.validated_data["nickname"]
    validar_nickname(nickname)
    profile_data = buscar_perfil_minecraft(nickname)
    return Response(
        {
            "nickname": profile_data["name"],
            "uuid": profile_data["id"],
            "avatar_url": f"https://mc-heads.net/avatar/{profile_data['id']}/64",
            "verified_profile": True,
            "account_owner_verified": False,
        }
    )


@api_view(["GET"])
def obtener_estado_reto(request, mode, difficulty):
    """Devuelve el estado público del reto sin revelar su objetivo."""
    try:
        catalog = cargar_catalogo()
        daily_target = obtener_objetivo_diario(mode, difficulty)
    except CatalogUnavailable as error:
        return Response({"detail": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    max_attempts = (
        6 if difficulty == DailyChallenge.Difficulty.HARD else None
    )
    return Response(
        {
            "day": daily_target["day"].isoformat(),
            "mode": mode,
            "difficulty": difficulty,
            "dataset_version": daily_target["version"],
            "max_attempts": max_attempts,
            "candidate_count": len(catalog["entries"][mode]),
            "target_count": len(catalog["targets"][mode]),
        }
    )


@api_view(["GET"])
def buscar_candidatos(request, mode):
    """Busca opciones del catálogo para el modo solicitado."""
    try:
        entries = cargar_catalogo()["entries"].get(mode)
    except CatalogUnavailable as error:
        return Response({"detail": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    if entries is None:
        return Response({"detail": "Modo desconocido."}, status=status.HTTP_404_NOT_FOUND)

    query = request.query_params.get("q", "").strip().casefold()
    if len(query) < 2:
        return Response({"results": []})
    results = [
        {"id": entry["id"], "name": entry["name"]}
        for entry in entries
        if query in entry["name"].casefold() or query in entry["id"].casefold()
    ][:15]
    return Response({"results": results})


@api_view(["POST"])
def enviar_intento(request, mode, difficulty):
    """Compara un intento y responde sin guardar progreso individual."""
    serializer = GuessSubmissionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        result = evaluar_intento(
            mode,
            difficulty,
            serializer.validated_data["guess_id"],
            serializer.validated_data["attempt_number"],
        )
    except CatalogUnavailable as error:
        return Response({"detail": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response(result, status=status.HTTP_200_OK)


@api_view(["GET"])
def obtener_reto_recetas(request, difficulty):
    """Entrega ingredientes y total diario, sin exponer las respuestas."""
    try:
        challenge = obtener_reto_diario_recetas(difficulty)
    except CatalogUnavailable as error:
        return Response({"detail": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    version = challenge["version"]
    ingredients = [
        {
            **ingredient,
            "image_url": crear_url_imagen_item(version, ingredient["image_id"]),
        }
        for ingredient in challenge["ingredients"]
    ]
    return Response(
        {
            "day": challenge["day"],
            "difficulty": difficulty,
            "dataset_version": version,
            "total": challenge["total"],
            "ingredients": ingredients,
            "silhouettes": [
                crear_url_imagen_item(version, entry["image_id"])
                for entry in challenge["targets"]
            ],
        }
    )


@api_view(["POST"])
def enviar_receta(request, difficulty):
    """Valida una mesa 3×3 y devuelve el resultado descubierto."""
    serializer = RecipeSubmissionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        result = validar_envio_cuadricula(
            difficulty,
            serializer.validated_data["grid"],
            serializer.validated_data["discovered_ids"],
            serializer.validated_data["found_egg_ids"],
        )
    except CatalogUnavailable as error:
        return Response({"detail": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    if result.get("image_id"):
        result["image_url"] = crear_url_imagen_item(
            cargar_catalogo()["version"],
            result["image_id"],
        )
    return Response(result)


def crear_url_imagen_item(version, identifier):
    """Construye la URL versionada del icono de un objeto."""
    return (
        "https://assets.rendermite.dev/icons/"
        f"{version}/items/minecraft/{identifier}.webp"
    )


resolver_perfil.throttle_scope = "profile"
obtener_estado_reto.throttle_scope = "read"
buscar_candidatos.throttle_scope = "read"
enviar_intento.throttle_scope = "guess"
obtener_reto_recetas.throttle_scope = "read"
enviar_receta.throttle_scope = "guess"
