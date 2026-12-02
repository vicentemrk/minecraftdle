"""Actualiza snapshots de Prismarine y versiones de objetos en caché."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from game.catalog import DATA_DIR, cargar_catalogo


PRISMARINE_FILES = (
    "blocks.json",
    "items.json",
    "entities.json",
    "recipes.json",
    "biomes.json",
    "attributes.json",
)
MINECRAFT_ITEMS_API_URL = (
    "https://minecraft-inventory-builder.com/api/v2/minecraft/items"
)


class Command(BaseCommand):
    help = "Refresh PrismarineJS data and the cached Minecraft Items API versions."

    def handle(self, *args, **options):
        """Descarga y valida todos los datos antes de reemplazar los snapshots."""
        version = settings.MINECRAFT_DATA_VERSION
        if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", version):
            raise CommandError("Version must be a dotted numeric Java version.")

        prismarine = {}
        base_url = (
            "https://raw.githubusercontent.com/PrismarineJS/minecraft-data/"
            f"master/data/pc/{version}/"
        )
        for filename in PRISMARINE_FILES:
            prismarine[filename] = self.obtener_json_remoto(base_url + filename)

        item_api_response = self.obtener_json_remoto(MINECRAFT_ITEMS_API_URL)
        if item_api_response.get("result") != "success":
            raise CommandError("Minecraft Items API returned an unsuccessful response.")
        api_content = item_api_response.get("content")
        if not isinstance(api_content, dict):
            raise CommandError("Minecraft Items API returned an invalid response envelope.")
        api_items = api_content.get("items")
        if not isinstance(api_items, list):
            raise CommandError("Minecraft Items API returned an invalid item catalog.")
        item_versions = []
        for item in api_items:
            item_id = item.get("name")
            version_added = item.get("version")
            if not isinstance(item_id, str):
                raise CommandError("Minecraft Items API returned an item without an ID.")
            if version_added is not None and not isinstance(version_added, str):
                raise CommandError(
                    f"Minecraft Items API returned an invalid version for {item_id}."
                )
            item_versions.append(
                {"id": item_id, "versionAdded": version_added}
            )

        version_dir = DATA_DIR / "prismarine" / version
        version_dir.mkdir(parents=True, exist_ok=True)
        for filename, payload in prismarine.items():
            self.guardar_json(version_dir / filename, payload)
        self.guardar_json(DATA_DIR / "minecraft_item_versions.json", item_versions)

        settings.MINECRAFT_DATA_VERSION = version
        cargar_catalogo.cache_clear()
        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded Prismarine {version} and cached item versions into {DATA_DIR}."
            )
        )

    def obtener_json_remoto(self, url):
        """Solicita una fuente JSON y reporta errores de red o contenido."""
        request = Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "Minecraftdle/1.0",
            },
        )
        try:
            with urlopen(request, timeout=20) as response:
                return json.loads(response.read())
        except HTTPError as error:
            raise CommandError(f"Data source returned HTTP {error.code}: {url}") from error
        except (URLError, TimeoutError, json.JSONDecodeError) as error:
            raise CommandError(f"Could not load valid JSON from {url}: {error}") from error

    def guardar_json(self, path, payload):
        """Escribe el archivo mediante reemplazo atómico."""
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = path.with_suffix(path.suffix + ".tmp")
        try:
            temporary_path.write_text(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )
            os.replace(temporary_path, path)
        except OSError as error:
            raise CommandError(f"Could not save game data to {path}: {error}") from error
