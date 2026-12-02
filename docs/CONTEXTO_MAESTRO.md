# Minecraftdle — contexto maestro

Guía de mantenimiento del Minecraftdle implementado. Las decisiones de producto
se resumen en [DECISIONES.md](./DECISIONES.md); las investigaciones de fuentes
se mantienen en `INVESTIGACION_VERSIONES_Y_FUENTES.md` y
`INVESTIGACION_APIS_IMAGENES.md`.

## 1. Producto actual

Minecraftdle es un juego web diario de adivinanzas. El flujo de la interfaz
separa nickname, selección de modo/dificultad y partida. Los retos cambian a
las 00:00 UTC.

| Modo | Mecánica |
| --- | --- |
| Bloques | Adivina el bloque a partir de atributos comparados |
| Objetos | Adivina el objeto a partir de atributos comparados |
| Criaturas | Adivina entre criaturas con seis atributos verificados |
| Crafteo | Adivina el resultado de una receta mediante pistas |
| Descubre la receta | Completa recetas en una cuadrícula interactiva 3×3 |

En los cuatro modos de adivinanza, Normal es ilimitado y Difícil termina al
sexto intento. Las recetas no consumen intentos: cada día contienen entre
18–32 respuestas en Normal o 32–36 en Difícil, más tres recetas bonus. Las
recetas shaped aceptan desplazamiento en la mesa y las shapeless aceptan sus
ingredientes en cualquier posición. Algunas familias de variantes se agrupan
en un único ingrediente o resultado.

El nickname y el progreso diario se guardan en localStorage. La resolución de
perfil público solo sirve para mostrar avatar: no comprueba la propiedad de la
cuenta. Las APIs de juego son stateless y no guardan guesses, puntuaciones,
rachas ni ranking. Los modelos heredados permanecen en el proyecto para no
eliminar datos previos, pero no son parte del flujo actual.

## 2. Estado actual verificado

- Datos de Minecraft Java **26.1**, almacenados bajo
  `game/data/prismarine/26.1/`.
- Catálogo cargado: **1.163 bloques, 493 objetos, 91 criaturas** (47 elegibles
  como objetivo) y **214 objetos con receta**. El modo de receta agrupa
  variantes y obtiene 566 objetivos agrupados.
- Paletas de ingredientes diarias observadas: 73 en Normal y 46 en Difícil;
  varían según las recetas elegidas para el día.
- Fuentes: PrismarineJS para datos Java versionados, Minecraft Items API
  cacheada para versiones disponibles, extractor del servidor oficial para
  atributos de criaturas; Rendermite para iconos, mc-api para render de mobs y
  MCHeads para avatar.
- Última suite verificada: 35 pruebas Django; `manage.py check` y
  `node --check game\static\game\game.js` pasan.
- Verificación en navegador: las tres pantallas pueden alcanzarse; el modo de
  recetas mostró la cuadrícula 3×3, el progreso diario y la paleta. En el
  viewport de escritorio y el viewport móvil de 390 px probados no hubo
  overflow horizontal; los textos de dificultad cambian según el modo.
- El workspace no está inicializado como repositorio Git.

Los conteos son una instantánea local, no un contrato permanente. Cambian al
actualizar los datos.

## 3. Estructura relevante

```text
minecraftdle/
├── docs/
│   ├── DECISIONES.md
│   ├── CONTEXTO_MAESTRO.md
│   ├── INVESTIGACION_VERSIONES_Y_FUENTES.md
│   └── INVESTIGACION_APIS_IMAGENES.md
├── scripts/
│   └── extract_mob_data.py
├── minecraftdle/
│   └── settings.py
└── game/
    ├── api.py
    ├── catalog.py
    ├── recipe_game.py
    ├── services.py
    ├── tests.py
    ├── management/commands/refresh_game_data.py
    ├── templates/game/index.html
    ├── static/game/game.js
    ├── static/game/game.css
    └── data/
        ├── minecraft_item_versions.json
        └── prismarine/26.1/
            ├── attributes.json
            ├── mob_attributes.json
            ├── blocks.json
            ├── entities.json
            ├── items.json
            ├── recipes.json
            └── biomes.json
```

La carpeta `db.sqlite3` contiene datos locales generados/heredados. No es la
fuente del catálogo ni se requiere para seleccionar los objetivos compartidos.

## 4. Configuración y ejecución

Requisitos Python y dependencias están fijados en `requirements.txt`. En el
workspace de Windows se usa un entorno virtual compartido en `AppMC\.venv`.
Desde la carpeta `AppMC`:

```powershell
& ".\.venv\Scripts\python.exe" -m pip install -r ".\minecraftdle\requirements.txt"
& ".\.venv\Scripts\python.exe" ".\minecraftdle\manage.py" migrate
& ".\.venv\Scripts\python.exe" ".\minecraftdle\manage.py" runserver 127.0.0.1:8000
```

Variables principales:

| Variable | Predeterminado | Uso |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Clave local insegura | Clave Django y semilla para objetivos diarios. Debe ser secreta, estable y compartida entre servidores. |
| `DJANGO_DEBUG` | `true` | Desactiva debug para despliegue. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Hosts permitidos separados por comas. |
| `MINECRAFT_DATA_VERSION` | `26.1` | Versión del snapshot Prismarine activo. |

Comprobaciones:

```powershell
& ".\.venv\Scripts\python.exe" ".\minecraftdle\manage.py" check
& ".\.venv\Scripts\python.exe" ".\minecraftdle\manage.py" makemigrations --check --dry-run
& ".\.venv\Scripts\python.exe" ".\minecraftdle\manage.py" test game
node --check ".\minecraftdle\game\static\game\game.js"
```

Para descargar datos Prismarine y el catálogo de versiones de items:

```powershell
& ".\.venv\Scripts\python.exe" ".\minecraftdle\manage.py" refresh_game_data
```

Para configurar el servicio web, PostgreSQL, estáticos y variables de entorno
en Render, consulta la [guía de despliegue](./DEPLOY_RENDER.md).

El comando primero descarga y valida sus respuestas. Al actualizar, no
regenera `mob_attributes.json`: ese archivo se extrae por separado usando la
versión verificada del servidor oficial. Reiniciar Django después de cambiar la
versión o los archivos de catálogo para limpiar la caché en memoria.

## 5. Datos y normalización

### Fuentes

- **PrismarineJS `minecraft-data`**: archivos versionados de bloques, objetos,
  entidades, recetas, biomas y atributos para Java 26.1.
- **Minecraft Items API**: se conserva localmente solo la correspondencia
  objeto → `versionAdded`. Las entradas sin versión quedan sin esa pista.
- **Datos de criaturas**: `scripts/extract_mob_data.py` verifica el SHA-1 del
  servidor oficial fijado, lee clases decompiladas, atributos de Prismarine y
  las listas de spawners de los JSON de biomas del servidor. Solo permite como
  objetivo a criaturas con los seis campos: vida, ataque base, armadura,
  altura, biomas naturales y dimensiones.
- **Imágenes**: Rendermite para iconos de bloques/objetos, mc-api para renders
  de criaturas y MCHeads para avatar. Son imágenes remotas; su disponibilidad
  no debe bloquear el juego. Revisar los derechos antes de publicar o
  redistribuir contenido visual.
- ASTROWORLD queda como investigación previa y no participa en el catálogo
  activo.

La extracción de spawners por bioma no representa todos los mecanismos
especiales de aparición del juego (por ejemplo, apariciones ligadas a
estructuras, eventos o reglas ejecutadas por código). No inferir cobertura
completa del mundo a partir de esa tabla. Un campo ausente se conserva como
desconocido y la criatura no se convierte en objetivo si falta cualquiera de
los seis atributos.

### Normalización

- Excluye del pool adivinable los bloques no jugables como `air`, `cave_air`,
  `void_air`, `structure_void` y `moving_piston`.
- Separa bloques de objetos para no duplicar nombres entre esos modos.
- Agrupa familias conocidas de ingredientes y resultados de recetas, incluidos
  tablones, ciertos materiales de madera y variantes de color.
- «Cantidad por crafteo» corresponde a las unidades producidas por la receta.
- `game/catalog.py` carga y transforma snapshots; `refresh_game_data` no
  consulta estas fuentes en cada guess.

## 6. Lógica diaria y comparación

`game/services.py` calcula los objetivos de adivinanza con HMAC-SHA256 sobre
versión, fecha UTC, modo y dificultad; la clave secreta evita revelar los
objetivos futuros a partir del índice. Normal y Difícil se separan. Los
objetivos se vuelven compartidos solo cuando todos los servidores usan la
misma versión, fecha y `DJANGO_SECRET_KEY`.

`game/recipe_game.py` elige determinísticamente objetivos agrupados para
recetas y valida ingredientes contra el conjunto diario. Las respuestas
agrupadas se consideran una sola receta. El progreso individual se mantiene
solo en el navegador.

Reglas de feedback:

| Tipo | Resultado |
| --- | --- |
| Igualdad exacta | Verde |
| Listas | Verde si los conjuntos son iguales, amarillo si se cruzan, rojo si no |
| Números | Amarillo a ≤20 % de diferencia relativa al objetivo; rojo en otro caso, con dirección |
| Tamaño de pila | Solo verde si es exacto; si no, rojo con dirección |
| Versión | Verde exacta, amarillo si coincide major/minor, rojo en otro caso |
| Dato no disponible | `unknown`, mostrado como «Sin dato» |

## 7. API HTTP actual

Prefijo común: `/api/v1/`.

| Método y ruta | Uso |
| --- | --- |
| `POST /profile/` | Resuelve perfil público para mostrar avatar; no registra jugador ni verifica propiedad. |
| `GET /candidates/<mode>/?q=<texto>` | Devuelve hasta 15 sugerencias, mínimo dos caracteres. No usa progreso del servidor. |
| `GET /daily/<mode>/<difficulty>/` | Devuelve fecha, versión y límites; nunca incluye el objetivo antes de terminar. |
| `POST /guess/<mode>/<difficulty>/` | Compara un ID con el objetivo diario. Incluye número de intento enviado por cliente, sin persistir progreso. |
| `GET /recipes/<difficulty>/` | Devuelve día, total, ingredientes, siluetas y versión; omite las respuestas. |
| `POST /recipes/<difficulty>/submit/` | Valida una cuadrícula y devuelve la receta coincidente. El navegador mantiene qué hallazgos ya descubrió. |

Modos de adivinanza: `block`, `item`, `mob`, `crafting`; modo de receta:
`recipe`. Dificultades: `normal`, `hard`. Los endpoints del ranking ya no
existen.

## 8. Interfaz y límites conocidos

- Página Django en `game/templates/game/index.html`; lógica en
  `game/static/game/game.js`; estilos en `game/static/game/game.css`.
- Controles de modo daltónico y sonido opcional; se guardan en localStorage.
- Adivinanzas recientes arriba; sugerencias filtran intentos usados.
- La cuadrícula 3×3 permite seleccionar ingrediente + casilla o arrastrar; se
  puede reutilizar la paleta y limpiar la mesa.
- El progreso se separa por nickname, fecha, modo, dificultad y versión.
  Estados inválidos o dañados se descartan con aviso. El usuario puede borrar
  el localStorage para reiniciar su progreso local.
- Las imágenes fallidas se ocultan conservando nombre/alternativa textual.
- Los nombres del catálogo pueden estar en inglés.
- La API de mc-api expone renders pero no un selector documentado de versión
  histórica; algunos renders podrían diferir del catálogo 26.1.
- El modo de receta revela una sola coincidencia por envío cuando varias
  recetas comparten exactamente la misma cuadrícula; las recetas diarias no
  descubiertas tienen prioridad sobre bonus.

## 9. Pendientes para producción

1. Definir seguridad de producción: clave estable, `DEBUG=False`, hosts,
   HTTPS, base de datos, estáticos, monitoreo y backups.
2. Revisar términos y licencias actuales de datos, renders y assets antes de
   distribución pública.
3. Decidir si hace falta cuenta verificada, ranking y retención en servidor.
4. Probar nuevas versiones y regenerar por separado el dataset de criaturas,
   preservando la trazabilidad y los campos incompletos.
5. Valorar traducción española del catálogo conservando IDs canónicos.

## 10. Guía para cambios futuros

1. Leer [DECISIONES.md](./DECISIONES.md), esta guía y las pruebas relacionadas.
2. Mantener catálogo en `catalog.py`, selección de respuestas en
   `services.py` y validación de recetas en `recipe_game.py`.
3. No incluir respuestas en endpoints diarios antes de acabar el reto.
4. Añadir pruebas focalizadas para reglas o casos límite modificados.
5. Nombrar en español las funciones propias: `snake_case` en Python y
   `camelCase` en JavaScript; conservar los nombres requeridos por Django o
   unittest, como `handle`, `__str__` y `setUp`.
6. Actualizar estos documentos al cambiar fuentes, endpoints, configuración,
   datos o comportamiento.
