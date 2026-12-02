"""Selección diaria y validación de recetas para la mesa interactiva."""

import hashlib
import hmac
from collections import Counter
from datetime import timezone as datetime_timezone

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .catalog import (
    CatalogUnavailable,
    obtener_nombre_ingrediente,
    obtener_clave_ingrediente,
    cargar_catalogo,
)


NORMAL_MIN_RECIPES = 18
NORMAL_MAX_RECIPES = 32
HARD_MIN_RECIPES = 32
HARD_MAX_RECIPES = 36
EASTER_EGG_COUNT = 3


def obtener_reto_diario_recetas(difficulty, day=None):
    """Genera objetivos e ingredientes deterministas para el día."""
    if difficulty not in {"normal", "hard"}:
        raise ValidationError({"difficulty": "Dificultad desconocida."})

    catalog = cargar_catalogo()
    entries = catalog["recipe_game"]
    if len(entries) < HARD_MAX_RECIPES + EASTER_EGG_COUNT:
        raise CatalogUnavailable("Not enough recipes are available for the daily challenge.")

    challenge_day = day or timezone.now().astimezone(datetime_timezone.utc).date()
    seed = f"{catalog['version']}:{challenge_day.isoformat()}:recipe:{difficulty}"
    ordered_entries = sorted(
        entries,
        key=lambda entry: calcular_resumen_diario(seed, entry["id"]),
    )
    count_seed = int.from_bytes(calcular_resumen_diario(seed, "count")[:4], "big")
    if difficulty == "normal":
        total = NORMAL_MIN_RECIPES + count_seed % (
            NORMAL_MAX_RECIPES - NORMAL_MIN_RECIPES + 1
        )
    else:
        total = HARD_MIN_RECIPES + count_seed % (
            HARD_MAX_RECIPES - HARD_MIN_RECIPES + 1
        )

    targets = ordered_entries[:total]
    easter_eggs = ordered_entries[total : total + EASTER_EGG_COUNT]
    item_lookup = catalog["items_by_name"]
    ingredients = crear_paleta_ingredientes(targets + easter_eggs, item_lookup)
    return {
        "day": challenge_day.isoformat(),
        "difficulty": difficulty,
        "version": catalog["version"],
        "total": total,
        "targets": targets,
        "easter_eggs": easter_eggs,
        "ingredients": ingredients,
    }


def validar_envio_cuadricula(difficulty, grid, discovered_ids, found_egg_ids, day=None):
    """Valida una cuadrícula y devuelve la receta nueva que coincide."""
    if not isinstance(grid, list) or len(grid) != 9:
        raise ValidationError({"grid": "La cuadrícula debe contener nueve casillas."})

    challenge = obtener_reto_diario_recetas(difficulty, day)
    allowed_groups = {
        ingredient["group_id"] for ingredient in challenge["ingredients"]
    }
    catalog = cargar_catalogo()
    normalized_grid = []
    for ingredient_id in grid:
        if ingredient_id is None:
            normalized_grid.append(None)
            continue
        if not isinstance(ingredient_id, str):
            raise ValidationError({"grid": "Hay un ingrediente inválido."})
        if ingredient_id not in catalog["items_by_name"]:
            raise ValidationError({"grid": "Hay un ingrediente inválido."})
        group_id = obtener_clave_ingrediente(ingredient_id)
        if group_id not in allowed_groups:
            raise ValidationError({"grid": "El ingrediente no está en la paleta diaria."})
        normalized_grid.append(group_id)

    target_ids = {entry["id"] for entry in challenge["targets"]}
    discovered_ids = set(discovered_ids)
    found_egg_ids = set(found_egg_ids)
    matches = buscar_recetas_coincidentes(normalized_grid, catalog["recipe_game"])
    match = next(
        (
            entry
            for entry in matches
            if entry["id"] in target_ids and entry["id"] not in discovered_ids
        ),
        next(
            (
                entry
                for entry in matches
                if entry["id"] not in target_ids
                and entry["id"] not in found_egg_ids
            ),
            next(
                (entry for entry in matches if entry["id"] in target_ids),
                matches[0] if matches else None,
            ),
        ),
    )
    if not match:
        return {
            "matched": False,
            "discovered_count": len(discovered_ids),
            "total": challenge["total"],
        }

    is_daily = match["id"] in target_ids
    already_found = (
        match["id"] in discovered_ids if is_daily else match["id"] in found_egg_ids
    )
    if is_daily and not already_found:
        discovered_ids.add(match["id"])
    elif not is_daily and not already_found:
        found_egg_ids.add(match["id"])

    return {
        "matched": True,
        "repeat": already_found,
        "is_daily": is_daily,
        "easter_egg": not is_daily,
        "id": match["id"],
        "name": match["name"],
        "image_id": match["image_id"],
        "discovered_count": len(discovered_ids),
        "total": challenge["total"],
        "completed": len(discovered_ids) == challenge["total"],
    }


def calcular_resumen_diario(seed, value):
    """Genera un resumen HMAC estable para ordenar objetivos del día."""
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        f"{seed}:{value}".encode("utf-8"),
        hashlib.sha256,
    ).digest()


def crear_paleta_ingredientes(recipe_entries, item_lookup):
    """Devuelve una paleta única agrupada por familia de ingrediente."""
    item_ids_by_group = {}
    for entry in recipe_entries:
        for recipe in entry["recipes"]:
            for ingredient_id in recipe["ingredients"]:
                item_ids_by_group.setdefault(
                    obtener_clave_ingrediente(ingredient_id),
                    set(),
                ).add(ingredient_id)

    ingredients = []
    for group_id, item_ids in sorted(item_ids_by_group.items()):
        item_id = min(item_ids)
        item = item_lookup[item_id]
        ingredients.append(
            {
                "group_id": group_id,
                "id": item_id,
                "name": obtener_nombre_ingrediente(item_id, item["name"]),
                "image_id": item_id,
            }
        )
    return ingredients


def buscar_recetas_coincidentes(grid, recipe_entries):
    """Encuentra todas las salidas cuya receta coincide con la cuadrícula."""
    matches = []
    for entry in recipe_entries:
        for recipe in entry["recipes"]:
            if coincide_receta(grid, recipe):
                matches.append(entry)
                break
    return matches


def coincide_receta(grid, recipe):
    """Comprueba recetas shapeless o patrones trasladables en la mesa."""
    if recipe["kind"] == "shapeless":
        expected = Counter(
            obtener_clave_ingrediente(ingredient)
            for ingredient in recipe["ingredients"]
        )
        actual = Counter(ingredient for ingredient in grid if ingredient is not None)
        return actual == expected

    pattern = [
        [
            obtener_clave_ingrediente(ingredient) if ingredient is not None else None
            for ingredient in row
        ]
        for row in recipe["pattern"]
    ]
    height = len(pattern)
    width = len(pattern[0])
    for top in range(4 - height):
        for left in range(4 - width):
            matches = True
            for row in range(3):
                for column in range(3):
                    pattern_row = row - top
                    pattern_column = column - left
                    expected = None
                    if 0 <= pattern_row < height and 0 <= pattern_column < width:
                        expected = pattern[pattern_row][pattern_column]
                    if grid[row * 3 + column] != expected:
                        matches = False
                        break
                if not matches:
                    break
            if matches:
                return True
    return False
