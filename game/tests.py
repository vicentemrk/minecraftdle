"""Pruebas de catálogo, reglas de juego, API y actualización de datos."""

from datetime import date, datetime, timezone as datetime_timezone
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .catalog import obtener_nombre_ingrediente, obtener_clave_ingrediente, cargar_catalogo
from .models import DailyChallenge, DailyResult, Guess, Player
from .recipe_game import (
    coincide_receta,
    obtener_reto_diario_recetas,
    validar_envio_cuadricula,
)
from .services import (
    comparar_elementos,
    comparar_atributo,
    obtener_fecha_utc,
    obtener_reto_diario_persistido,
    obtener_objetivo_diario,
    obtener_jugador_por_nickname,
    guardar_intento,
)


class AttributeComparisonTests(TestCase):
    def test_pistas_numericas_respetan_limite_del_veinte_por_ciento_y_direccion(self):
        self.assertEqual(comparar_atributo("health", 100, 80), ("yellow", "up"))
        self.assertEqual(comparar_atributo("health", 100, 79), ("red", "up"))
        self.assertEqual(comparar_atributo("health", 100, 120), ("yellow", "down"))

    def test_tamano_de_pila_exige_coincidencia_exacta(self):
        self.assertEqual(comparar_atributo("stack", 64, 16), ("red", "up"))

    def test_pistas_de_listas_detectan_solapamiento_parcial(self):
        self.assertEqual(
            comparar_atributo("biomes", ["plains", "forest"], ["forest", "desert"]),
            ("yellow", None),
        )
        self.assertEqual(
            comparar_atributo("biomes", ["plains"], ["desert"]),
            ("red", None),
        )

    def test_pistas_de_version_marcan_actualizacion_igual_y_ordenan_otras(self):
        self.assertEqual(comparar_atributo("version", "1.20.1", "1.20.4"), ("yellow", None))
        self.assertEqual(comparar_atributo("version", "1.20.4", "1.21.1"), ("red", "down"))


class CatalogTests(TestCase):
    def test_variantes_de_madera_y_color_comparten_etiquetas_de_ingrediente(self):
        self.assertEqual(
            obtener_nombre_ingrediente("oak_planks", "Oak Planks"),
            obtener_nombre_ingrediente("spruce_planks", "Spruce Planks"),
        )
        self.assertEqual(
            obtener_nombre_ingrediente("red_wool", "Red Wool"),
            obtener_nombre_ingrediente("blue_wool", "Blue Wool"),
        )

    def test_bloques_no_se_repiten_en_modo_objetos(self):
        catalog = cargar_catalogo()
        block_ids = {entry["id"] for entry in catalog["entries"]["block"]}
        item_ids = {entry["id"] for entry in catalog["entries"]["item"]}
        self.assertTrue(block_ids)
        self.assertTrue(item_ids)
        self.assertFalse(block_ids & item_ids)

    def test_modo_crafteo_solo_incluye_objetos_con_receta(self):
        catalog = cargar_catalogo()
        self.assertTrue(catalog["entries"]["crafting"])
        self.assertTrue(
            all(entry["recipes"] for entry in catalog["entries"]["crafting"])
        )

    def test_objetivos_de_criaturas_tienen_los_seis_campos_verificados(self):
        catalog = cargar_catalogo()
        required_fields = {
            "health",
            "damage",
            "armor",
            "height",
            "biomes",
            "dimensions",
        }

        self.assertTrue(catalog["targets"]["mob"])
        self.assertTrue(
            all(
                required_fields <= entry["attributes"].keys()
                for entry in catalog["targets"]["mob"]
            )
        )
        zombie = catalog["by_mode_and_id"][("mob", "zombie")]
        self.assertEqual(zombie["attributes"]["health"], 20)
        self.assertEqual(zombie["attributes"]["damage"], 3)
        self.assertEqual(zombie["attributes"]["armor"], 2)

    def test_intento_de_criatura_sin_campos_muestra_datos_desconocidos(self):
        catalog = cargar_catalogo()
        target = catalog["by_mode_and_id"][("mob", "zombie")]
        guess = catalog["by_mode_and_id"][("mob", "bee")]

        feedback = {
            field["attribute"]: field
            for field in comparar_elementos(target, guess)
        }

        self.assertEqual(feedback["biomes"]["status"], "unknown")
        self.assertEqual(feedback["dimensions"]["status"], "unknown")
        self.assertIsNone(feedback["biomes"]["guess_value"])

    def test_pistas_de_version_usan_datos_cacheados_de_minecraft_items_api(self):
        catalog = cargar_catalogo()
        diamond_sword = next(
            entry for entry in catalog["entries"]["item"] if entry["id"] == "diamond_sword"
        )
        short_grass = next(
            entry for entry in catalog["entries"]["block"] if entry["id"] == "short_grass"
        )

        self.assertEqual(diamond_sword["attributes"]["version"], "1.0")
        self.assertNotIn("version", short_grass["attributes"])


class RecipeGameTests(TestCase):
    def test_totales_diarios_de_recetas_son_deterministas_y_cumplen_rangos(self):
        day = date(2026, 1, 5)

        normal = obtener_reto_diario_recetas("normal", day)
        repeated_normal = obtener_reto_diario_recetas("normal", day)
        hard = obtener_reto_diario_recetas("hard", day)

        self.assertEqual(normal["total"], repeated_normal["total"])
        self.assertEqual(
            [entry["id"] for entry in normal["targets"]],
            [entry["id"] for entry in repeated_normal["targets"]],
        )
        self.assertIn(normal["total"], range(18, 33))
        self.assertIn(hard["total"], range(32, 37))
        self.assertEqual(len(normal["easter_eggs"]), 3)
        self.assertLess(len(normal["ingredients"]), 100)

    def test_resultados_de_variantes_de_color_comparten_objetivo(self):
        catalog = cargar_catalogo()
        harness = next(
            entry
            for entry in catalog["recipe_game"]
            if entry["id"] == "family:color:harness"
        )

        self.assertEqual(harness["name"], "Harness (cualquier color)")
        self.assertIn("black_harness", harness["variants"])
        self.assertIn("orange_harness", harness["variants"])

    def test_recetas_con_patron_se_desplazan_y_sin_patron_ignoran_posiciones(self):
        shaped = {
            "kind": "shaped",
            "pattern": [["oak_planks", None], ["oak_planks", "oak_planks"]],
            "ingredients": ["oak_planks"],
        }
        shifted_grid = [
            None, None, None,
            None, "family:planks", None,
            None, "family:planks", "family:planks",
        ]
        shapeless = {
            "kind": "shapeless",
            "ingredients": ["iron_ingot", "stick"],
        }

        self.assertTrue(coincide_receta(shifted_grid, shaped))
        self.assertTrue(
            coincide_receta(
                ["stick", None, None, None, None, None, None, None, "iron_ingot"],
                shapeless,
            )
        )

    def test_envio_de_receta_diaria_descubre_resultado_una_sola_vez(self):
        day = date(2026, 1, 5)
        challenge = obtener_reto_diario_recetas("normal", day)
        palette = {
            ingredient["group_id"]: ingredient["id"]
            for ingredient in challenge["ingredients"]
        }
        target = next(
            entry
            for entry in challenge["targets"]
            if entry["recipes"][0]["kind"] == "shaped"
        )
        recipe = target["recipes"][0]
        grid = [None] * 9
        for row_index, row in enumerate(recipe["pattern"]):
            for column_index, ingredient_id in enumerate(row):
                if ingredient_id is not None:
                    group_id = obtener_clave_ingrediente(ingredient_id)
                    grid[row_index * 3 + column_index] = palette[group_id]

        first = validar_envio_cuadricula("normal", grid, [], [], day)
        repeated = validar_envio_cuadricula("normal", grid, [target["id"]], [], day)

        self.assertTrue(first["matched"])
        self.assertTrue(first["is_daily"])
        self.assertFalse(first["repeat"])
        self.assertTrue(repeated["repeat"])

    def test_ingredientes_de_variantes_se_agrupan_y_material_default_se_omite(self):
        catalog = cargar_catalogo()
        white_bed = next(
            entry for entry in catalog["entries"]["block"] if entry["id"] == "white_bed"
        )
        purple_pane = next(
            entry
            for entry in catalog["entries"]["block"]
            if entry["id"] == "purple_stained_glass_pane"
        )

        self.assertIn("Tablones (cualquier tipo)", white_bed["attributes"]["recipe_ingredients"])
        self.assertIn("Lana (cualquier color)", white_bed["attributes"]["recipe_ingredients"])
        self.assertEqual(white_bed["attributes"]["recipe_ingredient_count"], 4)
        self.assertNotIn("material", purple_pane["attributes"])

    def test_objetivos_de_objetos_incluyen_propiedades_de_receta(self):
        challenge = obtener_reto_diario_persistido("item", "normal", date(2026, 1, 5))

        self.assertIn("stack", challenge.target_snapshot["attributes"])
        self.assertIn("craftable", challenge.target_snapshot["attributes"])
        self.assertIn("recipe_ingredient_count", challenge.target_snapshot["attributes"])

    def test_cada_modo_tiene_objetivos_diarios_distintos_por_dificultad(self):
        for mode in DailyChallenge.Mode.values:
            normal = obtener_reto_diario_persistido(mode, "normal", date(2026, 1, 1))
            hard = obtener_reto_diario_persistido(mode, "hard", date(2026, 1, 1))
            self.assertNotEqual(normal.target_id, hard.target_id)

    @patch("game.services.timezone.now")
    def test_limite_del_dia_se_calcula_en_utc(self, mocked_now):
        mocked_now.return_value = datetime(
            2026, 12, 1, 23, 59, tzinfo=datetime_timezone.utc
        )
        self.assertEqual(obtener_fecha_utc(), date(2026, 12, 1))
        mocked_now.return_value = datetime(
            2026, 12, 2, 0, 0, tzinfo=datetime_timezone.utc
        )
        self.assertEqual(obtener_fecha_utc(), date(2026, 12, 2))


class GuessSubmissionTests(TestCase):
    def setUp(self):
        self.player = Player.objects.create(
            nickname="TestPlayer",
            nickname_key="testplayer",
            uuid="0123456789abcdef0123456789abcdef",
            avatar_url="https://mc-heads.net/avatar/0123456789abcdef0123456789abcdef/64",
        )
        self.item_candidates = cargar_catalogo()["entries"]["item"]

    @patch("game.services.obtener_jugador_por_nickname")
    def test_modo_dificil_termina_tras_seis_intentos_unicos_incorrectos(self, get_player):
        get_player.return_value = self.player
        challenge = obtener_reto_diario_persistido("item", "hard")
        wrong_guesses = [
            entry["id"]
            for entry in self.item_candidates
            if entry["id"] != challenge.target_id
        ][:6]

        for index, guess_id in enumerate(wrong_guesses, start=1):
            response = guardar_intento("item", "hard", "TestPlayer", guess_id)
            self.assertEqual(response["attempt"], index)
            self.assertEqual(response["game_over"], index == 6)

        result = DailyResult.objects.get(player=self.player, challenge=challenge)
        self.assertFalse(result.solved)
        self.assertEqual(result.attempts, 6)
        self.assertEqual(Guess.objects.filter(challenge=challenge).count(), 6)

    @patch("game.services.obtener_jugador_por_nickname")
    def test_modo_normal_permite_mas_de_seis_intentos_incorrectos(self, get_player):
        get_player.return_value = self.player
        challenge = obtener_reto_diario_persistido("item", "normal")
        wrong_guesses = [
            entry["id"]
            for entry in self.item_candidates
            if entry["id"] != challenge.target_id
        ][:7]

        for guess_id in wrong_guesses:
            response = guardar_intento("item", "normal", "TestPlayer", guess_id)

        self.assertEqual(response["attempt"], 7)
        self.assertFalse(response["game_over"])
        self.assertFalse(
            DailyResult.objects.filter(player=self.player, challenge=challenge).exists()
        )

    @patch("game.services.obtener_jugador_por_nickname")
    def test_reto_resuelto_no_se_puede_reiniciar(self, get_player):
        get_player.return_value = self.player
        challenge = obtener_reto_diario_persistido("item", "normal")

        response = guardar_intento("item", "normal", "TestPlayer", challenge.target_id)

        self.assertTrue(response["solved"])
        self.assertTrue(response["game_over"])
        with self.assertRaises(ValidationError):
            guardar_intento(
                "item",
                "normal",
                "TestPlayer",
                next(
                    entry["id"]
                    for entry in self.item_candidates
                    if entry["id"] != challenge.target_id
                ),
            )
        self.assertEqual(
            DailyResult.objects.filter(player=self.player, challenge=challenge).count(),
            1,
        )

    @patch("game.services.obtener_jugador_por_nickname")
    def test_intento_repetido_no_consume_otro_intento(self, get_player):
        get_player.return_value = self.player
        challenge = obtener_reto_diario_persistido("item", "normal")
        wrong_guess = next(
            entry["id"]
            for entry in self.item_candidates
            if entry["id"] != challenge.target_id
        )
        guardar_intento("item", "normal", "TestPlayer", wrong_guess)

        with self.assertRaises(ValidationError):
            guardar_intento("item", "normal", "TestPlayer", wrong_guess)
        self.assertEqual(Guess.objects.filter(challenge=challenge).count(), 1)


class ProfileTests(TestCase):
    @patch("game.services.buscar_perfil_minecraft")
    def test_perfil_se_reutiliza_con_nickname_sin_distinguir_mayusculas(self, lookup):
        lookup.return_value = {
            "id": "0123456789abcdef0123456789abcdef",
            "name": "Alex",
        }

        first = obtener_jugador_por_nickname("Alex")
        second = obtener_jugador_por_nickname("aLeX")

        self.assertEqual(first.pk, second.pk)
        lookup.assert_called_once_with("Alex")

    @patch("game.services.buscar_perfil_minecraft")
    def test_nickname_invalido_se_rechaza_antes_de_consultar_perfil(self, lookup):
        with self.assertRaises(ValidationError):
            obtener_jugador_por_nickname("not a valid nick")
        lookup.assert_not_called()


class PublicApiTests(TestCase):
    @patch("game.api.buscar_perfil_minecraft")
    def test_consulta_de_perfil_no_crea_registros_persistentes(self, lookup):
        lookup.return_value = {"id": "0123456789abcdef0123456789abcdef", "name": "Alex"}

        response = self.client.post(
            "/api/v1/profile/",
            {"nickname": "Alex"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["account_owner_verified"])
        self.assertEqual(Player.objects.count(), 0)
        lookup.assert_called_once_with("Alex")

    def test_respuesta_diaria_no_revela_objetivo(self):
        response = self.client.get("/api/v1/daily/item/normal/")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("target_id", response.json())
        self.assertNotIn("target_name", response.json())
        self.assertEqual(response.json()["mode"], "item")

    def test_busqueda_de_candidatos_devuelve_sugerencias_del_modo(self):
        response = self.client.get("/api/v1/candidates/item/?q=diamond")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["results"])
        self.assertTrue(
            all("id" in result and "name" in result for result in response.json()["results"])
        )

    def test_busqueda_de_candidatos_no_carga_ni_guarda_progreso(self):
        player = Player.objects.create(
            nickname="SearchPlayer",
            nickname_key="searchplayer",
            uuid="fedcba9876543210fedcba9876543210",
            avatar_url="https://mc-heads.net/avatar/fedcba9876543210fedcba9876543210/64",
        )
        normal_challenge = obtener_reto_diario_persistido("item", "normal")
        hard_challenge = obtener_reto_diario_persistido("item", "hard")
        used_id = next(
            entry["id"]
            for entry in cargar_catalogo()["entries"]["item"]
            if "diamond" in entry["id"]
        )
        Guess.objects.create(
            player=player,
            challenge=normal_challenge,
            guessed_id=used_id,
            guessed_name=used_id,
            feedback=[],
        )

        normal_response = self.client.get(
            "/api/v1/candidates/item/",
            {"q": "diamond", "nickname": player.nickname, "difficulty": "normal"},
        )
        hard_response = self.client.get(
            "/api/v1/candidates/item/",
            {"q": "diamond", "nickname": player.nickname, "difficulty": "hard"},
        )

        self.assertIn(used_id, {item["id"] for item in normal_response.json()["results"]})
        self.assertIn(used_id, {item["id"] for item in hard_response.json()["results"]})

    def test_api_de_intentos_no_guarda_progreso_ni_crea_jugadores(self):
        target = obtener_objetivo_diario("item", "normal")["target"]

        response = self.client.post(
            "/api/v1/guess/item/normal/",
            {"guess_id": target["id"], "attempt_number": 1},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["solved"])
        self.assertEqual(Player.objects.count(), 0)
        self.assertEqual(Guess.objects.count(), 0)

    def test_reto_de_recetas_muestra_total_sin_revelar_objetivos(self):
        response = self.client.get("/api/v1/recipes/normal/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(response.json()["total"], range(18, 33))
        self.assertNotIn("targets", response.json())
        self.assertNotIn("answer", response.json())

    def test_envio_de_receta_devuelve_receta_diaria_descubierta(self):
        challenge = obtener_reto_diario_recetas("normal")
        target = next(
            entry
            for entry in challenge["targets"]
            if entry["recipes"][0]["kind"] == "shaped"
        )
        palette = {
            ingredient["group_id"]: ingredient["id"]
            for ingredient in challenge["ingredients"]
        }
        grid = [None] * 9
        for row_index, row in enumerate(target["recipes"][0]["pattern"]):
            for column_index, ingredient_id in enumerate(row):
                if ingredient_id is not None:
                    grid[row_index * 3 + column_index] = palette[
                        obtener_clave_ingrediente(ingredient_id)
                    ]

        response = self.client.post(
            "/api/v1/recipes/normal/submit/",
            {"grid": grid},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["matched"])
        self.assertTrue(response.json()["is_daily"])
        self.assertFalse(response.json()["repeat"])

    def test_pagina_inicial_se_muestra(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "MINECRAFTDLE")
        self.assertContains(response, "Descubre la receta")
        self.assertContains(response, "profile-screen")
        self.assertNotContains(response, "leaderboard")

    def test_endpoint_de_clasificacion_ya_no_existe(self):
        response = self.client.get("/api/v1/leaderboard/item/normal/")

        self.assertEqual(response.status_code, 404)


class RefreshGameDataTests(TestCase):
    def test_fallo_de_fuente_no_reemplaza_archivos_cacheados(self):
        with TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            version_dir = data_dir / "prismarine" / "26.1"
            version_dir.mkdir(parents=True)
            cached_blocks = version_dir / "blocks.json"
            cached_blocks.write_text('{"cached":true}', encoding="utf-8")

            def obtener_json_falso(url):
                if url.endswith("/items.json"):
                    raise CommandError("upstream unavailable")
                return {"fresh": True}

            with (
                patch(
                    "game.management.commands.refresh_game_data.DATA_DIR",
                    data_dir,
                ),
                patch(
                    "game.management.commands.refresh_game_data.Command.obtener_json_remoto",
                    side_effect=obtener_json_falso,
                ),
            ):
                with self.assertRaises(CommandError):
                    call_command("refresh_game_data", stdout=io.StringIO())

            self.assertEqual(cached_blocks.read_text(encoding="utf-8"), '{"cached":true}')

    def test_actualizacion_conserva_atributos_generados_de_criaturas(self):
        with TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            version_dir = data_dir / "prismarine" / "26.1"
            version_dir.mkdir(parents=True)
            generated_file = version_dir / "mob_attributes.json"
            generated_payload = {"version": "26.1", "entities": {"zombie": {}}}
            generated_file.write_text(
                json.dumps(generated_payload),
                encoding="utf-8",
            )

            def obtener_json_falso(url):
                if url == "https://minecraft-inventory-builder.com/api/v2/minecraft/items":
                    return {
                        "result": "success",
                        "content": {"items": [{"name": "stone", "version": "1.0"}]},
                    }
                return {"refreshed": True}

            with (
                patch(
                    "game.management.commands.refresh_game_data.DATA_DIR",
                    data_dir,
                ),
                patch(
                    "game.management.commands.refresh_game_data.Command.obtener_json_remoto",
                    side_effect=obtener_json_falso,
                ),
            ):
                call_command("refresh_game_data", stdout=io.StringIO())

            self.assertEqual(
                json.loads(generated_file.read_text(encoding="utf-8")),
                generated_payload,
            )
