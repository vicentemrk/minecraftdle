"""Extrae estadísticas verificables de criaturas desde el servidor 26.1."""

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path


VERSION = "26.1"
SERVER_SHA1 = "3872a7f07a1a595e651aef8b058dfc2bb3772f46"
MOB_ENTITY_TYPES = {
    "ambient",
    "animal",
    "hostile",
    "living",
    "mob",
    "passive",
    "water_creature",
}
ATTRIBUTE_PATTERN = re.compile(
    r"\.add\(Attributes\.([A-Z0-9_]+)"
    r"(?:\s*,\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)[fFdD]?)?\)"
)
BASE_FACTORY_PATTERN = re.compile(
    r"([A-Za-z0-9_]+)\.(create[A-Za-z0-9_]*Attributes)\s*\(\)"
)
CLASS_PATTERN = re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+([\w.]+))?")
REGISTER_PATTERN = re.compile(
    r'EntityType\.register\("([^"]+)",\s*Builder\.of\('
    r"([A-Za-z0-9_]+)::new,\s*MobCategory\.([A-Z_]+)"
)
ATTRIBUTE_IMPORT_PATTERN = re.compile(
    r"import (net\.minecraft\.world\.entity\.[\w.]+\.([A-Za-z0-9_]+));"
)


def leer_json(path):
    """Carga los datos fuente en formato JSON."""
    with path.open(encoding="utf-8") as data_file:
        return json.load(data_file)


def calcular_sha1(path):
    """Calcula el SHA-1 del artefacto oficial para verificar su identidad."""
    digest = hashlib.sha1()
    with path.open("rb") as binary_file:
        for chunk in iter(lambda: binary_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def convertir_camel_a_nombre_atributo(name):
    """Convierte nombres camelCase de Prismarine a constantes Java."""
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).upper()


def extraer_cuerpo_metodo(source, method_name):
    """Obtiene el cuerpo de un método Java respetando llaves anidadas."""
    signature = re.search(
        r"public static AttributeSupplier\.Builder\s+"
        + re.escape(method_name)
        + r"\s*\(\)\s*\{",
        source,
    )
    if not signature:
        return None

    start = signature.end()
    cursor = start
    depth = 1
    while cursor < len(source) and depth:
        if source[cursor] == "{":
            depth += 1
        elif source[cursor] == "}":
            depth -= 1
        cursor += 1
    if depth:
        return None
    return source[start : cursor - 1]


def extraer_cuerpo_metodo_booleano(source, method_name):
    """Extrae el cuerpo de un método booleano Java."""
    signature = re.search(
        r"(?:public|protected|private)\s+(?:final\s+)?boolean\s+"
        + re.escape(method_name)
        + r"\s*\([^)]*\)\s*\{",
        source,
    )
    if not signature:
        return None

    start = signature.end()
    cursor = start
    depth = 1
    while cursor < len(source) and depth:
        if source[cursor] == "{":
            depth += 1
        elif source[cursor] == "}":
            depth -= 1
        cursor += 1
    if depth:
        return None
    return source[start : cursor - 1]


class MobSource:
    """Resuelve registros y atributos desde las clases del servidor."""

    def __init__(self, source_dir, entity_type_source, attributes):
        """Prepara las clases, registros y valores predeterminados."""
        self.source_dir = source_dir
        self.entity_type_source = entity_type_source
        self.defaults = {
            convertir_camel_a_nombre_atributo(attribute["name"]): attribute["default"]
            for attribute in attributes
        }
        self.classes = {}
        self.cargar_clases()

    def cargar_clases(self):
        """Indexa las clases Java disponibles para resolver herencia."""
        for path in self.source_dir.rglob("*.java"):
            source = path.read_text(encoding="utf-8", errors="replace")
            declaration = CLASS_PATTERN.search(source)
            if declaration:
                self.classes.setdefault(declaration.group(1), []).append(
                    (path, source, declaration.group(2))
                )

    def obtener_registros_entidades(self):
        """Lee las entidades registradas y relaciona sus clases Java."""
        source = self.entity_type_source.read_text(encoding="utf-8")
        imports = {
            match.group(2): match.group(1).replace(".", "/") + ".java"
            for match in ATTRIBUTE_IMPORT_PATTERN.finditer(source)
        }
        registrations = {}
        for match in REGISTER_PATTERN.finditer(source):
            identifier, class_name, category = match.groups()
            registrations[identifier] = {
                "class_name": class_name,
                "category": category,
                "imports": imports,
            }
        return registrations

    def buscar_fuente_clase(self, class_name, imports):
        """Localiza el archivo Java correspondiente a una clase."""
        expected_path = imports.get(class_name)
        candidates = self.classes.get(class_name, [])
        if expected_path:
            expected = self.source_dir / expected_path
            for candidate in candidates:
                if candidate[0] == expected:
                    return candidate

        entity_candidates = [
            candidate
            for candidate in candidates
            if "world" in candidate[0].parts and "entity" in candidate[0].parts
        ]
        if len(entity_candidates) == 1:
            return entity_candidates[0]
        if len(candidates) == 1:
            return candidates[0]
        return None

    def obtener_atributos(self, class_name, imports):
        """Resuelve atributos heredados y valores predeterminados."""
        attributes, resolved = self.resolver_atributos(class_name, "createAttributes", imports, set())
        return attributes, resolved

    def usa_ataque_base(self, class_name, imports, seen=None):
        """Comprueba si la entidad usa su atributo de ataque base."""
        seen = set() if seen is None else seen
        if class_name in seen:
            return False
        seen.add(class_name)
        source_info = self.buscar_fuente_clase(class_name, imports)
        if not source_info:
            return False
        _, source, parent_name = source_info
        body = extraer_cuerpo_metodo_booleano(source, "doHurtTarget")
        if body is not None:
            return (
                "super.doHurtTarget(" in body
                or "getAttributeValue(Attributes.ATTACK_DAMAGE)" in body
            )
        if parent_name:
            return self.usa_ataque_base(parent_name.rsplit(".", 1)[-1], imports, seen)
        return False

    def resolver_atributos(self, class_name, method_name, imports, seen):
        """Resuelve los atributos declarados por la clase y sus bases."""
        key = (class_name, method_name)
        if key in seen:
            return {}, False
        seen.add(key)

        source_info = self.buscar_fuente_clase(class_name, imports)
        if not source_info:
            return {}, False
        _, source, parent_name = source_info
        body = extraer_cuerpo_metodo(source, method_name)
        if body is None and parent_name:
            return self.resolver_atributos(
                parent_name.rsplit(".", 1)[-1],
                method_name,
                imports,
                seen,
            )
        if body is None:
            return {}, False

        attributes = {}
        base_factory = BASE_FACTORY_PATTERN.search(body)
        resolved = True
        if base_factory:
            base_attributes, resolved = self.resolver_atributos(
                base_factory.group(1),
                base_factory.group(2),
                imports,
                seen,
            )
            attributes.update(base_attributes)

        for match in ATTRIBUTE_PATTERN.finditer(body):
            name, explicit_value = match.groups()
            if explicit_value is not None:
                attributes[name] = float(explicit_value)
            elif name in self.defaults:
                attributes[name] = self.defaults[name]
        return attributes, resolved


def obtener_spawns_por_bioma(server_jar, version):
    """Recoge los spawners declarados en los JSON oficiales de biomas."""
    spawns = {}
    with zipfile.ZipFile(server_jar) as outer_jar:
        nested_jars = [
            name
            for name in outer_jar.namelist()
            if name.startswith(f"META-INF/versions/{version}/") and name.endswith(".jar")
        ]
        if len(nested_jars) != 1:
            raise ValueError(f"Expected one embedded server jar for {version}.")
        with zipfile.ZipFile(outer_jar.open(nested_jars[0])) as server:
            for path in server.namelist():
                prefix = "data/minecraft/worldgen/biome/"
                if not path.startswith(prefix) or not path.endswith(".json"):
                    continue
                biome_id = path[len(prefix) : -len(".json")]
                biome = json.loads(server.read(path))
                for category_spawns in biome.get("spawners", {}).values():
                    for spawn in category_spawns:
                        entity_id = spawn.get("type", "").removeprefix("minecraft:")
                        if entity_id:
                            spawns.setdefault(entity_id, set()).add(biome_id)
    return spawns


def extraer_datos(server_jar, source_dir, entity_type_source, prismarine_dir):
    """Genera registros y filtra objetivos con los seis campos requeridos."""
    if calcular_sha1(server_jar) != SERVER_SHA1:
        raise ValueError(f"Server jar SHA-1 does not match the official {VERSION} artifact.")

    entities = leer_json(prismarine_dir / "entities.json")
    biomes = leer_json(prismarine_dir / "biomes.json")
    attributes = leer_json(prismarine_dir / "attributes.json")
    biome_by_name = {biome["name"]: biome for biome in biomes}
    spawns = obtener_spawns_por_bioma(server_jar, VERSION)
    source = MobSource(source_dir, entity_type_source, attributes)
    registrations = source.obtener_registros_entidades()

    records = {}
    for entity in entities:
        if entity.get("type") not in MOB_ENTITY_TYPES:
            continue
        identifier = entity["name"]
        registration = registrations.get(identifier)
        values = {}
        resolved = False
        if registration:
            values, resolved = source.obtener_atributos(
                registration["class_name"],
                registration["imports"],
            )

        natural_biomes = sorted(spawns.get(identifier, set()))
        biome_records = [
            biome_by_name[biome_id]
            for biome_id in natural_biomes
            if biome_id in biome_by_name
        ]
        mob_attributes = {}
        if "MAX_HEALTH" in values:
            mob_attributes["health"] = values["MAX_HEALTH"]
        if resolved:
            mob_attributes["damage"] = (
                values.get("ATTACK_DAMAGE", 0)
                if source.usa_ataque_base(
                    registration["class_name"],
                    registration["imports"],
                )
                else 0
            )
        if "ARMOR" in values:
            mob_attributes["armor"] = values["ARMOR"]
        if entity.get("height") is not None:
            mob_attributes["height"] = entity["height"]
        if biome_records:
            mob_attributes["biomes"] = [
                biome["displayName"] for biome in biome_records
            ]
            mob_attributes["dimensions"] = sorted(
                {
                    biome["dimension"]
                    for biome in biome_records
                    if biome.get("dimension")
                }
            )

        required_fields = {
            "health",
            "damage",
            "armor",
            "height",
            "biomes",
            "dimensions",
        }
        missing_fields = sorted(required_fields - mob_attributes.keys())
        records[identifier] = {
            "attributes": mob_attributes,
            "missing_fields": missing_fields,
            "eligible_target": not missing_fields,
        }

    eligible_count = sum(record["eligible_target"] for record in records.values())
    return {
        "version": VERSION,
        "source": {
            "server_jar_sha1": SERVER_SHA1,
            "mob_attributes": "Official server class defaults + PrismarineJS 26.1",
            "biomes": "Official server 26.1 biome spawner tables",
        },
        "eligible_target_count": eligible_count,
        "entities": records,
    }


def ejecutar():
    """Valida argumentos y escribe el dataset de criaturas."""
    parser = argparse.ArgumentParser(
        description="Extract verified Minecraft 26.1 mob data from the official server jar."
    )
    parser.add_argument("--server-jar", type=Path, required=True)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--entity-type-source", type=Path, required=True)
    parser.add_argument("--prismarine-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()

    try:
        dataset = extraer_datos(
            arguments.server_jar,
            arguments.source_dir,
            arguments.entity_type_source,
            arguments.prismarine_dir,
        )
    except (OSError, ValueError, zipfile.BadZipFile, json.JSONDecodeError) as error:
        parser.error(str(error))

    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        json.dumps(dataset, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(
        f"Wrote {len(dataset['entities'])} mobs "
        f"({dataset['eligible_target_count']} eligible targets) to {arguments.output}"
    )


if __name__ == "__main__":
    ejecutar()
