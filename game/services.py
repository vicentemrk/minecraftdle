"""Reglas de retos, perfiles y comparación de pistas de Minecraftdle."""

import hashlib
import hmac
import json
import re
from datetime import timedelta, timezone as datetime_timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from .catalog import CatalogUnavailable, cargar_catalogo
from .models import DailyChallenge, DailyResult, Guess, Player


class ProfileServiceUnavailable(APIException):
    status_code = 503
    default_detail = "El servicio de perfiles de Minecraft no está disponible."
    default_code = "profile_service_unavailable"


def obtener_fecha_utc():
    """Devuelve la fecha actual según el reinicio diario en UTC."""
    return timezone.now().astimezone(datetime_timezone.utc).date()


def obtener_elemento(mode, entry_id):
    """Valida que el identificador pertenezca al modo seleccionado."""
    catalog = cargar_catalogo()
    entry = catalog["by_mode_and_id"].get((mode, entry_id))
    if entry is None:
        raise ValidationError({"guess_id": "El elemento no pertenece a este modo."})
    return entry


def obtener_reto_diario_persistido(mode, difficulty, day=None):
    """Obtiene o crea el reto persistido usado por el flujo histórico."""
    if mode not in DailyChallenge.Mode.values:
        raise ValidationError({"mode": "Modo desconocido."})
    if difficulty not in DailyChallenge.Difficulty.values:
        raise ValidationError({"difficulty": "Dificultad desconocida."})

    challenge_day = day or obtener_fecha_utc()
    defaults = crear_valores_reto(mode, difficulty, challenge_day)
    challenge, _ = DailyChallenge.objects.get_or_create(
        day=challenge_day,
        mode=mode,
        difficulty=difficulty,
        defaults=defaults,
    )
    return challenge


def obtener_objetivo_diario(mode, difficulty, day=None):
    """Elige de forma determinista el objetivo compartido del día."""
    if mode not in DailyChallenge.Mode.values:
        raise ValidationError({"mode": "Modo desconocido."})
    if difficulty not in DailyChallenge.Difficulty.values:
        raise ValidationError({"difficulty": "Dificultad desconocida."})

    challenge_day = day or obtener_fecha_utc()
    catalog = cargar_catalogo()
    candidates = catalog["targets"][mode]
    if len(candidates) < 2:
        raise CatalogUnavailable(f"Not enough candidates for {mode}.")

    seed = f"{catalog['version']}:{challenge_day.isoformat()}:{mode}:{difficulty}"
    index = calcular_indice_diario(seed, len(candidates))
    if difficulty == DailyChallenge.Difficulty.HARD:
        normal_seed = (
            f"{catalog['version']}:{challenge_day.isoformat()}:{mode}:"
            f"{DailyChallenge.Difficulty.NORMAL}"
        )
        normal_index = calcular_indice_diario(normal_seed, len(candidates))
        if index == normal_index:
            index = (index + 1) % len(candidates)

    return {
        "day": challenge_day,
        "target": candidates[index],
        "version": catalog["version"],
    }


def crear_valores_reto(mode, difficulty, day):
    """Prepara la instantánea inmutable de un reto persistido."""
    daily_target = obtener_objetivo_diario(mode, difficulty, day)
    target = daily_target["target"]
    return {
        "target_id": target["id"],
        "target_name": target["name"],
        "target_snapshot": target,
        "dataset_version": daily_target["version"],
    }


def calcular_indice_diario(seed, count):
    """Deriva un índice reproducible con la clave secreta del servidor."""
    digest = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        seed.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return int.from_bytes(digest, "big") % count


def obtener_jugador_por_nickname(nickname):
    """Busca o registra el perfil público asociado al nickname."""
    validar_nickname(nickname)

    nickname_key = nickname.lower()
    existing_player = Player.objects.filter(nickname_key=nickname_key).first()
    if existing_player:
        return existing_player

    profile = buscar_perfil_minecraft(nickname)
    try:
        player, _ = Player.objects.get_or_create(
            nickname_key=nickname_key,
            defaults={
                "nickname": profile["name"],
                "uuid": profile["id"],
                "avatar_url": f"https://mc-heads.net/avatar/{profile['id']}/64",
            },
        )
    except IntegrityError:
        player = Player.objects.get(nickname_key=nickname_key)
    return player


def validar_nickname(nickname):
    """Rechaza nicknames que no cumplan el formato de Minecraft."""
    if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", nickname or ""):
        raise ValidationError(
            {"nickname": "El nickname debe tener entre 3 y 16 letras, números o guiones bajos."}
        )


def buscar_perfil_minecraft(nickname):
    """Consulta el servicio oficial para resolver nickname y UUID."""
    url = (
        "https://api.minecraftservices.com/minecraft/profile/lookup/name/"
        + quote(nickname, safe="")
    )
    request = Request(url, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=5) as response:
            profile = json.loads(response.read())
    except HTTPError as error:
        if error.code == 404:
            raise ValidationError({"nickname": "No se encontró ese perfil de Minecraft."}) from error
        raise ProfileServiceUnavailable() from error
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ProfileServiceUnavailable() from error

    profile_id = profile.get("id")
    profile_name = profile.get("name")
    if not profile_id or not profile_name:
        raise ProfileServiceUnavailable("La respuesta de perfiles no contiene un perfil válido.")
    return {"id": profile_id, "name": profile_name}


def comparar_elementos(target, guess):
    """Construye las pistas comparando cada atributo disponible."""
    target_attributes = target["attributes"]
    guess_attributes = guess["attributes"]
    feedback = []
    for key in target_attributes:
        if key == "material" and "default" in {
            target_attributes[key],
            guess_attributes.get(key),
        }:
            continue
        if key not in guess_attributes:
            feedback.append(
                {
                    "attribute": key,
                    "status": "unknown",
                    "direction": None,
                    "guess_value": None,
                }
            )
            continue
        target_value = target_attributes[key]
        guess_value = guess_attributes[key]
        status, direction = comparar_atributo(key, target_value, guess_value)
        feedback.append(
            {
                "attribute": key,
                "status": status,
                "direction": direction,
                "guess_value": guess_value,
            }
        )
    feedback.sort(key=lambda result: result["attribute"])
    if not feedback:
        raise ValidationError({"guess_id": "No hay atributos comparables para este intento."})
    return feedback


def comparar_atributo(key, target_value, guess_value):
    """Clasifica un atributo como exacto, cercano, distinto o desconocido."""
    if son_valores_iguales(target_value, guess_value):
        return "green", None

    if isinstance(target_value, list) and isinstance(guess_value, list):
        if set(target_value).intersection(guess_value):
            return "yellow", None
        return "red", None

    if key == "version":
        target_version = extraer_numeros_version(target_value)
        guess_version = extraer_numeros_version(guess_value)
        if target_version and guess_version:
            if target_version[:2] == guess_version[:2]:
                return "yellow", None
            return "red", "up" if target_version > guess_version else "down"
        return "red", None

    if es_numero(target_value) and es_numero(guess_value):
        direction = "up" if target_value > guess_value else "down"
        if key == "stack":
            return "red", direction
        difference = abs(target_value - guess_value)
        relative_difference = difference / abs(target_value) if target_value else difference
        if relative_difference <= 0.2:
            return "yellow", direction
        return "red", direction

    return "red", None


def son_valores_iguales(first, second):
    """Compara listas como conjuntos y otros valores directamente."""
    if isinstance(first, list) and isinstance(second, list):
        return set(first) == set(second)
    return first == second


def es_numero(value):
    """Reconoce números sin tratar booleanos como cantidades."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def extraer_numeros_version(value):
    """Extrae hasta tres componentes numéricos de una versión."""
    numbers = re.findall(r"\d+", str(value))
    return tuple(int(number) for number in numbers[:3]) if numbers else ()


def guardar_intento(mode, difficulty, nickname, guess_id):
    """Guarda un intento en los modelos heredados del ranking."""
    challenge = obtener_reto_diario_persistido(mode, difficulty)
    player = obtener_jugador_por_nickname(nickname)
    with transaction.atomic():
        return guardar_intento_bloqueado(mode, difficulty, player, challenge, guess_id)


def evaluar_intento(mode, difficulty, guess_id, attempt_number):
    """Evalúa un intento sin guardar progreso individual en el servidor."""
    if attempt_number < 1:
        raise ValidationError({"attempt_number": "El intento debe ser mayor que cero."})
    max_attempts = 6 if difficulty == DailyChallenge.Difficulty.HARD else None
    if max_attempts is not None and attempt_number > max_attempts:
        raise ValidationError({"attempt_number": "Ya se agotaron los intentos de este reto."})

    daily_target = obtener_objetivo_diario(mode, difficulty)
    guess = obtener_elemento(mode, guess_id)
    target = daily_target["target"]
    feedback = comparar_elementos(target, guess)
    solved = guess_id == target["id"]
    game_over = solved or (
        max_attempts is not None and attempt_number >= max_attempts
    )
    response = {
        "attempt": attempt_number,
        "guess": {"id": guess["id"], "name": guess["name"]},
        "feedback": feedback,
        "solved": solved,
        "game_over": game_over,
        "attempts_remaining": (
            max_attempts - attempt_number if max_attempts is not None else None
        ),
    }
    if game_over:
        response["answer"] = {"id": target["id"], "name": target["name"]}
    return response


def guardar_intento_bloqueado(mode, difficulty, player, challenge, guess_id):
    """Persiste un intento heredado dentro de la transacción activa."""
    existing_result = DailyResult.objects.filter(
        player=player,
        challenge=challenge,
    ).first()
    if existing_result:
        raise ValidationError({"detail": "Este reto ya tiene un resultado final."})

    guess = obtener_elemento(mode, guess_id)
    if Guess.objects.filter(
        player=player,
        challenge=challenge,
        guessed_id=guess_id,
    ).exists():
        raise ValidationError({"guess_id": "Ya usaste ese elemento en este reto."})

    attempt_count = Guess.objects.filter(player=player, challenge=challenge).count()
    max_attempts = (
        6 if difficulty == DailyChallenge.Difficulty.HARD else None
    )
    if max_attempts is not None and attempt_count >= max_attempts:
        raise ValidationError({"detail": "Ya se agotaron los intentos de este reto."})

    target = challenge.target_snapshot
    feedback = comparar_elementos(target, guess)
    attempt_number = attempt_count + 1
    solved = guess_id == challenge.target_id
    Guess.objects.create(
        player=player,
        challenge=challenge,
        guessed_id=guess_id,
        guessed_name=guess["name"],
        feedback=feedback,
    )

    game_over = solved or (max_attempts is not None and attempt_number >= max_attempts)
    result = None
    if game_over:
        streak = calcular_racha_actual(player, challenge.day, mode, difficulty) if solved else 0
        result = DailyResult.objects.create(
            player=player,
            challenge=challenge,
            attempts=attempt_number,
            solved=solved,
            streak=streak,
            finished_at=timezone.now(),
        )

    response = {
        "attempt": attempt_number,
        "guess": {"id": guess["id"], "name": guess["name"]},
        "feedback": feedback,
        "solved": solved,
        "game_over": game_over,
        "attempts_remaining": (
            max_attempts - attempt_number if max_attempts is not None else None
        ),
    }
    if result:
        response["result"] = {
            "attempts": result.attempts,
            "streak": result.streak,
        }
        response["answer"] = {
            "id": challenge.target_id,
            "name": challenge.target_name,
        }
    return response


def calcular_racha_actual(player, day, mode, difficulty):
    """Cuenta días resueltos consecutivos para el ranking heredado."""
    earlier_days = DailyResult.objects.filter(
        player=player,
        solved=True,
        challenge__mode=mode,
        challenge__difficulty=difficulty,
        challenge__day__lt=day,
    ).values_list("challenge__day", flat=True).order_by("-challenge__day")
    streak = 1
    expected_day = day - timedelta(days=1)
    for earlier_day in earlier_days:
        if earlier_day != expected_day:
            break
        streak += 1
        expected_day -= timedelta(days=1)
    return streak
