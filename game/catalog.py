"""Carga y normaliza los datos locales de Minecraft para los modos de juego."""

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings


DATA_DIR = Path(__file__).resolve().parent / "data"
MOB_ENTITY_TYPES = {
    "ambient",
    "animal",
    "hostile",
    "living",
    "mob",
    "passive",
    "water_creature",
}
NON_GUESSABLE_BLOCKS = {
    "air",
    "cave_air",
    "void_air",
    "structure_void",
    "moving_piston",
}
COLORS = (
    "light_gray",
    "light_blue",
    "white",
    "orange",
    "magenta",
    "yellow",
    "lime",
    "pink",
    "gray",
    "cyan",
    "purple",
    "blue",
    "brown",
    "green",
    "red",
    "black",
)
COLOR_VARIANT_INGREDIENTS = {
    "wool": "Lana (cualquier color)",
    "carpet": "Alfombra (cualquier color)",
    "dye": "Tinte (cualquier color)",
    "stained_glass": "Cristal tintado (cualquier color)",
    "stained_glass_pane": "Panel de cristal tintado (cualquier color)",
    "concrete": "Concreto (cualquier color)",
    "concrete_powder": "Polvo de concreto (cualquier color)",
    "glazed_terracotta": "Terracota esmaltada (cualquier color)",
    "shulker_box": "Caja de shulker (cualquier color)",
    "banner": "Estandarte (cualquier color)",
    "candle": "Vela (cualquier color)",
    "bed": "Cama (cualquier color)",
    "terracotta": "Terracota (cualquier color)",
}
WOOD_TYPES = {
    "oak",
    "spruce",
    "birch",
    "jungle",
    "acacia",
    "dark_oak",
    "bamboo",
    "mangrove",
    "cherry",
    "pale_oak",
    "crimson",
    "warped",
}
WOOD_PARTS = {"log", "wood", "stem", "hyphae"}


class CatalogUnavailable(RuntimeError):
    pass


def leer_json(path):
    """Lee un snapshot JSON y normaliza errores de archivo o formato."""
    try:
        with path.open(encoding="utf-8") as data_file:
            return json.load(data_file)
    except (OSError, json.JSONDecodeError) as error:
        raise CatalogUnavailable(f"Game data is unavailable: {path.name}") from error


@lru_cache(maxsize=1)
def cargar_catalogo():
    """Prepara una sola vez los catálogos y objetivos elegibles."""
    version = settings.MINECRAFT_DATA_VERSION
    version_dir = DATA_DIR / "prismarine" / version
    blocks = leer_json(version_dir / "blocks.json")
    items = leer_json(version_dir / "items.json")
    entities = leer_json(version_dir / "entities.json")
    recipes = leer_json(version_dir / "recipes.json")
    mob_dataset = leer_json(version_dir / "mob_attributes.json")
    item_version_data = leer_json(DATA_DIR / "minecraft_item_versions.json")
    item_names = {item["id"]: item["displayName"] for item in items}
    item_names_by_id = {item["id"]: item["name"] for item in items}
    items_by_name = {
        item["name"]: {
            "id": item["name"],
            "name": item["displayName"],
            "numeric_id": item["id"],
        }
        for item in items
    }

    item_versions = {
        entry["id"]: entry["versionAdded"]
        for entry in item_version_data
        if entry.get("versionAdded")
    }
    mob_records = mob_dataset["entities"]

    block_names = {
        entry["name"]
        for entry in blocks
        if entry["name"] not in NON_GUESSABLE_BLOCKS
    }
    block_entries = []
    item_ids_by_name = {item["name"]: item["id"] for item in items}
    for block in blocks:
        if block["name"] not in block_names:
            continue
        recipe_list = recipes.get(str(item_ids_by_name.get(block["name"], "")), [])
        block_entries.append(
            crear_entrada_catalogo(
                block["name"],
                block["displayName"],
                "block",
                {
                    "material": (
                        None if block.get("material") == "default" else block.get("material")
                    ),
                    "hardness": block.get("hardness"),
                    "resistance": block.get("resistance"),
                    "stack": block.get("stackSize"),
                    "diggable": block.get("diggable"),
                    "version": item_versions.get(block["name"]),
                },
                recipe_list,
                item_names,
                item_names_by_id,
            )
        )

    item_entries = []
    for item in items:
        if item["name"] in block_names or item["name"] == "air":
            continue
        item_entries.append(
            crear_entrada_catalogo(
                item["name"],
                item["displayName"],
                "item",
                {
                    "stack": item.get("stackSize"),
                    "version": item_versions.get(item["name"]),
                },
                recipes.get(str(item["id"]), []),
                item_names,
                item_names_by_id,
            )
        )

    mob_entries = []
    for entity in entities:
        if entity.get("type") not in MOB_ENTITY_TYPES:
            continue
        record = mob_records.get(entity["name"], {})
        mob_entry = crear_entrada_catalogo(
            entity["name"],
            entity["displayName"],
            "mob",
            record.get("attributes", {}),
            [],
            item_names,
            item_names_by_id,
        )
        mob_entry["eligible_target"] = record.get("eligible_target", False)
        mob_entries.append(mob_entry)

    entries = {
        "block": agregar_claves_adivinanza(block_entries),
        "item": agregar_claves_adivinanza(item_entries),
        "mob": agregar_claves_adivinanza(mob_entries),
    }
    entries["crafting"] = [
        entry
        for entry in entries["item"]
        if entry["recipes"]
    ]
    return {
        "version": version,
        "entries": entries,
        "targets": {
            **entries,
            "mob": [entry for entry in entries["mob"] if entry["eligible_target"]],
        },
        "recipe_game": crear_catalogo_recetas(recipes, items),
        "items_by_name": items_by_name,
        "by_mode_and_id": {
            (mode, entry["id"]): entry
            for mode, mode_entries in entries.items()
            for entry in mode_entries
        },
    }


def crear_catalogo_recetas(recipes, items):
    """Compila recetas y agrupa resultados equivalentes por variante."""
    items_by_id = {item["id"]: item for item in items}
    raw_entries = []
    for output_id, raw_recipes in recipes.items():
        try:
            numeric_output_id = int(output_id)
        except (TypeError, ValueError):
            continue
        output_item = items_by_id.get(numeric_output_id)
        if not output_item:
            continue

        compiled_recipes = []
        seen_recipes = set()
        for raw_recipe in raw_recipes:
            result = raw_recipe.get("result", {})
            try:
                result_id = int(result.get("id"))
            except (TypeError, ValueError):
                continue
            if result_id != numeric_output_id:
                continue

            pattern = raw_recipe.get("inShape")
            if pattern:
                compiled = compilar_receta_con_patron(pattern, items_by_id)
            else:
                compiled = compilar_receta_sin_patron(
                    raw_recipe.get("ingredients"),
                    items_by_id,
                )
            if not compiled:
                continue

            compiled["output_count"] = result.get("count", 1)
            recipe_key = json.dumps(compiled, sort_keys=True)
            if recipe_key not in seen_recipes:
                seen_recipes.add(recipe_key)
                compiled_recipes.append(compiled)

        if compiled_recipes:
            raw_entries.append(
                {
                    "id": output_item["name"],
                    "name": output_item["displayName"],
                    "recipes": compiled_recipes,
                }
            )

    wood_output_suffixes = {}
    color_output_suffixes = {}
    for entry in raw_entries:
        for wood_type in WOOD_TYPES:
            prefix = f"{wood_type}_"
            if entry["id"].startswith(prefix):
                wood_output_suffixes.setdefault(entry["id"][len(prefix) :], set()).add(
                    wood_type
                )
                break
        for color in COLORS:
            prefix = f"{color}_"
            if entry["id"].startswith(prefix):
                color_output_suffixes.setdefault(
                    entry["id"][len(prefix) :],
                    set(),
                ).add(color)
                break

    grouped_entries = {}
    for entry in raw_entries:
        group_id, group_name = agrupar_resultado_receta(
            entry["id"],
            entry["name"],
            wood_output_suffixes,
            color_output_suffixes,
        )
        group = grouped_entries.setdefault(
            group_id,
            {
                "id": group_id,
                "name": group_name,
                "image_id": entry["id"],
                "variants": [],
                "recipes": [],
            },
        )
        group["variants"].append(entry["id"])
        group["recipes"].extend(entry["recipes"])

    for group in grouped_entries.values():
        group["variants"].sort()
        group["image_id"] = group["variants"][0]
        unique_recipes = {}
        for recipe in group["recipes"]:
            key = json.dumps(recipe, sort_keys=True)
            unique_recipes[key] = recipe
        group["recipes"] = list(unique_recipes.values())

    return sorted(grouped_entries.values(), key=lambda entry: entry["id"])


def agrupar_resultado_receta(
    identifier,
    display_name,
    wood_output_suffixes,
    color_output_suffixes,
):
    """Asigna una familia común a los resultados con variantes."""
    if identifier.endswith("_planks"):
        return "family:planks", "Tablones (cualquier tipo)"

    for color in COLORS:
        prefix = f"{color}_"
        if identifier.startswith(prefix):
            family = identifier[len(prefix) :]
            family_name = COLOR_VARIANT_INGREDIENTS.get(family)
            if family_name or len(color_output_suffixes.get(family, set())) > 1:
                family_name = family_name or (
                    f"{display_name[len(color.replace('_', ' ').title()) :].strip()} "
                    "(cualquier color)"
                )
                return f"family:color:{family}", family_name

    for wood_type in WOOD_TYPES:
        prefix = f"{wood_type}_"
        if identifier.startswith(prefix):
            suffix = identifier[len(prefix) :]
            if len(wood_output_suffixes.get(suffix, set())) > 1:
                base_name = display_name[len(wood_type.replace("_", " ").title()) :].strip()
                return (
                    f"family:wood:{suffix}",
                    f"{base_name} (cualquier madera)",
                )

    return f"item:{identifier}", display_name


def compilar_receta_con_patron(pattern, items_by_id):
    """Normaliza una receta con patrón de hasta tres por tres casillas."""
    if not isinstance(pattern, list) or not pattern or len(pattern) > 3:
        return None
    width = max((len(row) for row in pattern if isinstance(row, list)), default=0)
    if not width or width > 3 or any(not isinstance(row, list) for row in pattern):
        return None

    normalized_pattern = []
    for row in pattern:
        normalized_row = []
        for ingredient_id in row:
            if ingredient_id is None:
                normalized_row.append(None)
                continue
            if not isinstance(ingredient_id, int):
                return None
            ingredient = items_by_id.get(ingredient_id)
            if not ingredient:
                return None
            normalized_row.append(ingredient["name"])
        normalized_pattern.append(normalized_row + [None] * (width - len(row)))

    while normalized_pattern and all(value is None for value in normalized_pattern[0]):
        normalized_pattern.pop(0)
    while normalized_pattern and all(value is None for value in normalized_pattern[-1]):
        normalized_pattern.pop()
    if not normalized_pattern:
        return None

    while all(row[0] is None for row in normalized_pattern):
        normalized_pattern = [row[1:] for row in normalized_pattern]
    while all(row[-1] is None for row in normalized_pattern):
        normalized_pattern = [row[:-1] for row in normalized_pattern]

    return {
        "kind": "shaped",
        "pattern": normalized_pattern,
        "ingredients": sorted(
            {
                ingredient
                for row in normalized_pattern
                for ingredient in row
                if ingredient is not None
            }
        ),
    }


def compilar_receta_sin_patron(ingredients, items_by_id):
    """Normaliza una receta cuyos ingredientes no tienen posiciones fijas."""
    if not isinstance(ingredients, list) or not ingredients:
        return None
    ingredient_names = []
    for ingredient_id in ingredients:
        if not isinstance(ingredient_id, int):
            return None
        ingredient = items_by_id.get(ingredient_id)
        if not ingredient:
            return None
        ingredient_names.append(ingredient["name"])
    return {
        "kind": "shapeless",
        "ingredients": ingredient_names,
    }


def crear_entrada_catalogo(
    identifier,
    display_name,
    mode,
    attributes,
    raw_recipes,
    item_names,
    item_names_by_id,
):
    """Construye un elemento con sus atributos y recetas comparables."""
    recipes = []
    for recipe in raw_recipes:
        result = recipe.get("result", {})
        ingredients = obtener_nombres_ingredientes(recipe, item_names, item_names_by_id)
        recipes.append(
            {
                "ingredients": ingredients,
                "output_count": result.get("count"),
                "shaped": bool(recipe.get("inShape")),
            }
        )
    normalized_attributes = {
        key: value
        for key, value in attributes.items()
        if value is not None and value != [] and value != {}
    }
    if mode in {"block", "item"}:
        ingredients = sorted(
            {
                ingredient
                for recipe in recipes
                for ingredient in recipe["ingredients"]
            }
        )
        output_counts = sorted(
            {
                recipe["output_count"]
                for recipe in recipes
                if recipe["output_count"] is not None
            }
        )
        normalized_attributes.update(
            {
                "craftable": bool(recipes),
                "recipe_ingredient_count": len(ingredients),
                "recipe_ingredients": ingredients,
                "recipe_output_count": output_counts or [0],
            }
        )
    return {
        "id": identifier,
        "name": display_name,
        "mode": mode,
        "attributes": normalized_attributes,
        "recipes": recipes,
    }


def obtener_nombres_ingredientes(recipe, item_names, item_names_by_id):
    """Obtiene nombres legibles y agrupados para los ingredientes."""
    ingredient_ids = set()
    for row in recipe.get("inShape", []):
        ingredient_ids.update(value for value in row if isinstance(value, int))
    for ingredient in recipe.get("ingredients", []):
        if isinstance(ingredient, int):
            ingredient_ids.add(ingredient)
    return sorted(
        {
            obtener_nombre_ingrediente(
                item_names_by_id[item_id],
                item_names[item_id],
            )
            for item_id in ingredient_ids
            if item_id in item_names and item_id in item_names_by_id
        }
    )


def obtener_nombre_ingrediente(identifier, display_name):
    """Traduce variantes reconocidas a un nombre de familia común."""
    if identifier.endswith("_planks"):
        return "Tablones (cualquier tipo)"

    for color in COLORS:
        prefix = f"{color}_"
        if identifier.startswith(prefix):
            family = COLOR_VARIANT_INGREDIENTS.get(identifier[len(prefix):])
            if family:
                return family

    identifier_without_stripped = identifier.removeprefix("stripped_")
    for wood_type in WOOD_TYPES:
        if any(
            identifier_without_stripped == f"{wood_type}_{wood_part}"
            for wood_part in WOOD_PARTS
        ):
            return "Tronco o madera (cualquier tipo)"

    return display_name


def obtener_clave_ingrediente(identifier):
    """Obtiene la clave usada para comparar variantes equivalentes."""
    if identifier.endswith("_planks"):
        return "family:planks"

    for color in COLORS:
        prefix = f"{color}_"
        if identifier.startswith(prefix):
            family = identifier[len(prefix) :]
            if family in COLOR_VARIANT_INGREDIENTS:
                return f"family:color:{family}"

    identifier_without_stripped = identifier.removeprefix("stripped_")
    for wood_type in WOOD_TYPES:
        if any(
            identifier_without_stripped == f"{wood_type}_{wood_part}"
            for wood_part in WOOD_PARTS
        ):
            return "family:wood_material"

    return identifier


def agregar_claves_adivinanza(entries):
    """Agrega la clave estable que usa el buscador de respuestas."""
    for entry in entries:
        entry["guess_key"] = entry["id"]
    return entries
