# Decisiones del producto y del proyecto

Este documento registra las decisiones confirmadas para Minecraftdle. Para el
estado técnico y los comandos de operación, consulta el
[contexto maestro](./CONTEXTO_MAESTRO.md).

## Alcance del juego

- La versión activa del catálogo es Minecraft Java Edition **26.1**.
- El flujo tiene tres pantallas: nickname, selección de modo/dificultad y juego.
- Hay cinco modos diarios: **Bloques**, **Objetos**, **Criaturas**,
  **Crafteo** (adivinar el resultado) y **Descubre la receta** (construir una
  receta en una mesa 3×3).
- Los retos se sincronizan por fecha UTC y cambian a las 00:00 UTC.
- En los cuatro modos de adivinanza, Normal permite intentos ilimitados y
  Difícil permite hasta seis. En Descubre la receta no se penalizan los errores:
  Normal presenta entre 18 y 32 resultados y Difícil entre 32 y 36, además de
  tres recetas extra que no cuentan para el reto.
- Las recetas con forma aceptan patrones desplazados; las recetas sin forma
  aceptan los ingredientes en cualquier casilla. Variantes de ingredientes y
  resultados conocidos se agrupan como una familia (por ejemplo, tablones,
  lana y arneses de cualquier color).
- En Normal se pueden activar siluetas para las respuestas de recetas. La
  puntuación local aplica un multiplicador de 0.96 si se usaron y se apagaron,
  o 0.93 si siguen activas al completar el reto. Difícil no ofrece siluetas.

## Identidad y progreso

- El nickname no tiene contraseña ni verifica la propiedad de una cuenta. La
  búsqueda pública del perfil de Minecraft solo resuelve el nombre/UUID para
  mostrar un avatar opcional; si falla, se puede jugar con un avatar genérico.
- El navegador recuerda el nickname y guarda localmente el progreso diario,
  asociado al nickname, fecha, modo, dificultad y versión del catálogo.
- Los APIs de juego no guardan guesses ni resultados individuales. No se
  conserva progreso en un servidor, no hay rachas persistentes y no se incluye
  ranking en esta versión. Los modelos heredados permanecen para no borrar
  datos existentes, pero el flujo actual no depende de ellos.

## Datos e imágenes

- PrismarineJS `minecraft-data` es la fuente versionada del catálogo Java de
  bloques, objetos, criaturas, biomas y recetas.
- Las versiones de objetos se completan con la copia local de la respuesta de
  Minecraft Items API. Si esa fuente no proporciona una versión, no se inventa
  una pista.
- Los seis atributos de las criaturas objetivo (vida, ataque base, armadura,
  altura, biomas naturales y dimensiones) se incluyen solo cuando están
  verificados. El conjunto actual contiene 47 objetivos elegibles.
- ASTROWORLD no se usa como fuente activa del catálogo.
- Los iconos de bloques/objetos se enlazan desde Rendermite con la versión
  activa; las criaturas usan el render de mc-api y los avatares usan MCHeads.
  Los proveedores pueden fallar sin bloquear la partida. No se copian ni
  redistribuyen localmente los assets de Minecraft.
- El frontend y las instrucciones están en español. Los nombres de catálogo
  pueden aparecer en inglés.

## Reglas de pistas e interfaz

- Verde: atributo exacto. Amarillo: lista parcialmente coincidente, misma
  actualización mayor/menor o valor numérico a no más del 20 % del objetivo.
  Rojo: sin coincidencia; los números y las versiones comparables muestran una
  flecha hacia el valor objetivo. El tamaño de pila solo coincide si es exacto.
- Un atributo ausente se muestra como «Sin dato», nunca con un valor fabricado.
- Los intentos más recientes se muestran arriba. Las opciones ya usadas se
  excluyen de las sugerencias del reto actual.
- «Cantidad por crafteo» describe las unidades producidas por la receta.
- La interfaz ofrece modo daltónico y sonidos opcionales, apagados por defecto.

## Decisiones técnicas

- Django, Django REST Framework, Django templates, JavaScript y CSS; no se
  añade un framework de frontend.
- SQLite permanece como base de desarrollo y para los modelos heredados.
- Los retos de adivinanza se seleccionan determinísticamente con HMAC desde la
  versión del catálogo, el día UTC, el modo y la dificultad. El servicio debe
  usar el mismo `DJANGO_SECRET_KEY` para que todos compartan el objetivo.
- Las respuestas de recetas también se seleccionan determinísticamente por
  versión, fecha UTC y dificultad.
- `MINECRAFT_DATA_VERSION` configura el catálogo; su valor activo y
  predeterminado es `26.1`.

## Pendientes antes de una publicación amplia

- Revisar licencias, atribuciones y condiciones vigentes de fuentes y assets.
- Decidir si se necesita una identidad verificada y un ranking competitivo.
- Definir secreto estable, `DEBUG=False`, hosts, HTTPS, base de datos de
  producción, estáticos, monitoreo y política de privacidad.
- Probar cobertura y compatibilidad antes de actualizar la versión o regenerar
  los datos. Mantener documentadas las limitaciones de los datos de criaturas.
