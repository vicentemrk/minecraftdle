# Investigación: versiones 26.x, catálogo y assets

**Revisado:** 1 de diciembre de 2026  
**Alcance:** Minecraft Java Edition, fuentes del catálogo y opciones de
imágenes para Minecraftdle. La aplicación ya usa Prismarine 26.1; esta nota
preserva la investigación de versiones y documenta el estado aplicado.

## Resumen ejecutivo

- **26.3 es la versión estable más reciente** en el manifiesto oficial de
  Mojang; 26.4 aparece como snapshot/pre-release, no como release estable.
- **PrismarineJS `minecraft-data` tiene datos publicados para 26.1**, que es la
  versión que consume actualmente la aplicación. La cobertura de otras
  versiones cambia; comprobar el directorio exacto antes de actualizar.
- **ASTROWORLD no está verificado como fuente 26.x completa.** Su página
  principal muestra «Java 26.2», pero el endpoint de versiones y los valores
  `versionAdded` observados en items/mobs llegan solo hasta versiones 1.21.x.
  Su catálogo de 100 objetos y 76 criaturas tampoco sustituye al catálogo
  completo de Prismarine.
- La aplicación conserva **Prismarine como fuente principal de datos
  versionados**. ASTROWORLD no participa en el catálogo activo.
- `minecraft-assets` es un conjunto de archivos y metadatos de texturas, **no
  una API REST**. Tiene una base 26.1; no se encontró base 26.2/26.3. Antes de
  redistribuir u hospedar texturas de Minecraft hay que revisar las condiciones
  oficiales de Mojang: no asumir que el repositorio comunitario concede
  derechos sobre los assets.

## 1. ¿Qué versión existe y cuál conviene?

El manifiesto oficial de
[Mojang](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json)
enumera 26.1, 26.2 y 26.3 como releases. Al consultarlo el 1 de diciembre de
2026, `latest.release` era **26.3** y `latest.snapshot` era `26.4-pre-3`.
Las notas de lanzamiento oficiales corresponden a
[26.1](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-1),
[26.2](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-2) y
[26.3](https://www.minecraft.net/en-us/article/minecraft-java-edition-26-3).

| Versión | Estado según Mojang | Datos Prismarine y assets comprobados |
| --- | --- | --- |
| 26.1 | Release | `minecraft-data` publica `blocks.json`, `items.json`, `entities.json`, `recipes.json`, `biomes.json`, `language.json` y otros archivos en [`data/pc/26.1`](https://github.com/PrismarineJS/minecraft-data/tree/master/data/pc/26.1). `minecraft-assets` publica carpetas de bloques, objetos y entidades, además de índices de texturas en [`data/26.1`](https://github.com/PrismarineJS/minecraft-assets/tree/master/data/26.1). |
| 26.2 | Release | No se encontró un directorio [`data/pc/26.2`](https://github.com/PrismarineJS/minecraft-data/tree/master/data/pc/26.2) ni [`data/26.2`](https://github.com/PrismarineJS/minecraft-assets/tree/master/data/26.2) en esos repositorios. |
| 26.3 | Release más reciente | No se encontró un directorio [`data/pc/26.3`](https://github.com/PrismarineJS/minecraft-data/tree/master/data/pc/26.3) ni [`data/26.3`](https://github.com/PrismarineJS/minecraft-assets/tree/master/data/26.3) en esos repositorios. El descriptor oficial de 26.3 sí publica el cliente y un `assetIndex`, pero estos son recursos oficiales crudos, no un catálogo JSON ya normalizado para el juego. |

El descriptor oficial de 26.3 incluye enlaces a `client.jar` y a su índice de
assets en el
[manifiesto de versión de Mojang](https://piston-meta.mojang.com/v1/packages/754b6bcf687e94523b96959bb4b55345144b4c70/26.3.json).
Eso ofrece una ruta de extracción propia si se necesita la versión más nueva,
pero requiere procesar el jar/índice, normalizar sus datos y probar cada
categoría. No es un endpoint simple que devuelva directamente el formato
actual de Minecraftdle.

## 2. Cobertura de las fuentes de datos

### PrismarineJS `minecraft-data`

El repositorio describe una base estructurada por edición y versión. Para
26.1 publica directamente los archivos que más necesita Minecraftdle:
bloques, objetos, entidades, recetas, biomas y nombres. El catálogo actual ya
consume ese formato versionado para construir los pools y comparar atributos.

**Valoración:** la fuente principal activa. El workspace guarda el snapshot
26.1 local; consultar el árbol versionado para los archivos disponibles. El
repositorio identifica su proyecto con licencia MIT, pero esto **no convierte
las texturas originales de Mojang en assets libres**; datos y assets gráficos
deben evaluarse por separado.

### ASTROWORLD API

La [página y documentación de ASTROWORLD](https://api.astroworldmc.com/)
describe endpoints JSON de items, mobs, biomas, versiones y otros recursos. La
documentación enumera, entre otros, campos de receta y `versionAdded`, y declara
un límite gratuito de 100 requests por minuto y atribución visible mediante un
enlace.

Se observaron estas diferencias entre su portada y sus endpoints:

- La portada indica «Java 26.2», pero
  [`/api/v1/versions`](https://api.astroworldmc.com/api/v1/versions) devolvió
  36 versiones, con las entradas más recientes en 1.21.0–1.21.4; las consultas
  `?search=26.2` y `?search=26.3` devolvieron cero resultados.
- [`/api/v1/items`](https://api.astroworldmc.com/api/v1/items) devolvió 100
  entradas; los `versionAdded` observados llegaban hasta 1.21.4.
- [`/api/v1/mobs`](https://api.astroworldmc.com/api/v1/mobs) devolvió 76
  entradas; los `versionAdded` observados llegaban hasta 1.21.x.

Por lo tanto, el rótulo «Java 26.2» no basta para concluir que el contenido
detallado de cada recurso está actualizado a 26.2. Conviene confirmar con el
proveedor qué representa ese rótulo o verificar la cobertura de cada entidad
antes de depender de ella para respuestas del día.

**Valoración:** útil para atributos curados que Prismarine no ofrece (por
ejemplo, comportamiento o drops), pero no es un sustituto completo de
`minecraft-data`. Para 26.x debe tratarse como opcional hasta tener evidencia de
versión por registro.

### Fuente oficial Mojang

El [manifiesto de versiones de Mojang](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json)
es la autoridad para saber qué releases existen y encontrar los descriptores de
descarga. El descriptor de cada release da acceso al cliente y a su índice de
assets. No expone por sí mismo el catálogo normalizado de bloques, items,
entidades y recetas que la aplicación necesita.

**Valoración:** fuente de verdad para versiones y origen oficial para una
eventual extracción propia; más trabajo que consumir los JSON ya procesados de
Prismarine.

## 3. Imágenes y bibliotecas de assets

### PrismarineJS `minecraft-assets`

El repositorio
[minecraft-assets](https://github.com/PrismarineJS/minecraft-assets) entrega
carpetas de imágenes y archivos de mapeo por versión. En 26.1 están presentes
los conjuntos de `items`, `blocks` y `entity`, junto con índices como
`items_textures.json` y `blocks_textures.json`. Se describe como datos generados
a partir de assets del cliente de Minecraft y contempla actualizaciones
mediante workflows del propio repositorio.

No es una API HTTP de imágenes. Se puede usar como dataset/paquete y servir
archivos estáticos desde la aplicación, o usar el wrapper de Node documentado
por el proyecto. Para Django no hace falta adoptar Node si se consumen
estáticamente los PNG y sus mappings.

En la revisión, el README todavía enumeraba versiones hasta 1.21.8, mientras
que el directorio 26.1 sí estaba presente. Esto muestra que hay que mirar las
carpetas realmente publicadas y no basarse solo en la lista del README. No se
encontraron carpetas 26.2/26.3.

### Derechos de uso

El repositorio `minecraft-assets` no mostraba un archivo de licencia en su
listado de archivos raíz revisado; su README dice que los archivos son assets
generados del cliente. Las
[Minecraft Usage Guidelines de Mojang](https://www.minecraft.net/en-us/usage-guidelines)
incluyen los gráficos y texturas entre los assets de Minecraft y advierten que
no se deben redistribuir archivos del juego. En consecuencia:

- No copiar texturas al proyecto ni publicar un CDN propio sin revisar
  expresamente los términos aplicables.
- El hecho de que un tercero publique PNGs o que el código de una biblioteca
  tenga licencia abierta no demuestra que esas imágenes tengan la misma
  licencia.
- Antes de integrar imágenes, decidir si se cuenta con permiso/uso permitido;
  si no, usar iconografía propia y original o dejar los assets fuera.

## 4. Estado aplicado: Minecraft Java 26.1

`MINECRAFT_DATA_VERSION` tiene valor predeterminado 26.1 en
[`settings.py`](../minecraftdle/minecraftdle/settings.py). El snapshot local
incluye datos Prismarine de bloques, objetos, entidades, biomas, atributos y
recetas. `refresh_game_data` descarga esos archivos y el catálogo de versiones
de Minecraft Items API; ASTROWORLD ya no participa en la actualización ni en
la carga del catálogo.

La aplicación tiene 91 registros de criaturas y 47 objetivos elegibles. La
selección exige seis campos: vida, ataque base, armadura, altura, biomas y
dimensiones. El extractor
[`extract_mob_data.py`](../scripts/extract_mob_data.py) fija el SHA-1
`3872a7f07a1a595e651aef8b058dfc2bb3772f46` del servidor oficial Minecraft
26.1, obtiene valores de atributos de las clases y defaults de Prismarine, y
lee los arrays `spawners` de los JSON de biomas del servidor.

**Límite importante:** la lista de spawners por bioma no modela por sí sola
todos los mecanismos especiales de aparición del juego. Apariciones ligadas a
estructuras, eventos, comandos o reglas ejecutadas desde código pueden quedar
fuera. Los biomas extraídos describen presencia en las tablas de spawners, no
una afirmación de todas las formas posibles de encontrar a una criatura en un
mundo. Los campos ausentes no se completan por inferencia y excluyen la
criatura como respuesta diaria.

Los objetivos se calculan ahora en APIs stateless por versión, fecha UTC, modo
y dificultad con HMAC; no se persiste progreso individual nuevo. Los modelos
históricos siguen en el proyecto, pero no controlan el flujo web activo.
Las imágenes se documentan aparte en
[`INVESTIGACION_APIS_IMAGENES.md`](./INVESTIGACION_APIS_IMAGENES.md).

## 5. Recomendación

1. El catálogo del proyecto ya está actualizado a 26.1. No cambiar la
   configuración únicamente porque otra release exista: comprobar primero la
   cobertura concreta de todos los archivos y regenerar/revisar los datos de
   criaturas de forma independiente.
2. Mantener Prismarine como fuente primaria. Minecraft Items API es un
   complemento de versiones de objetos y no debe rellenar atributos no
   verificados.
3. Tratar ASTROWORLD como inactivo hasta que su contenido tenga cobertura de
   versión e IDs verificada.
4. Mantener la limitación explícita de spawns especiales; no presentar los
   biomas de los JSON como el conjunto exhaustivo de aparición natural.
5. Revisar términos y derechos antes de cambiar la estrategia de imágenes.

**Conclusión:** Minecraftdle usa 26.1 con un conjunto de objetivos de
criaturas estrictamente filtrado. Una actualización posterior requiere
confirmar archivos de Prismarine, actualizar el snapshot, volver a generar los
atributos de criaturas desde la versión oficial correspondiente y ejecutar
pruebas antes de cambiar la versión predeterminada.
