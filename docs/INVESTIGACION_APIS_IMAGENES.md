# Investigación: imágenes remotas de Minecraftdle

**Revisado:** 2 de diciembre de 2026  
**Necesidad:** iconos de bloques/objetos, renders de criaturas y avatar.

## Decisión actual

| Uso | Fuente | Integración y limitación |
| --- | --- | --- |
| Bloques y objetos | [Rendermite CDN](https://rendermite.dev/) | URL de icono de item, versionada con `MINECRAFT_DATA_VERSION`; fallback si falta. |
| Criaturas | [mc-api](https://mc-api.bisai.dev/docs) | Render PNG del modelo. La especificación no ofrece selector de versión histórica; depende del dataset/render disponible en el servicio. |
| Avatar | [MCHeads](https://mc-heads.net/) | URL de avatar por UUID de Minecraft; avatar genérico si falla. |

Las imágenes no se descargan ni se copian al proyecto. Un CDN de terceros no
concede derechos sobre el arte original de Minecraft. Antes de distribución
pública, revisar las [Minecraft Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines)
y condiciones actuales de cada proveedor.

## 1. Iconos de objetos y bloques: Rendermite

El proyecto documenta los iconos hospedados en
[hosted-icons](https://github.com/nodecraft/rendermite/blob/main/docs/hosted-icons.md)
con rutas de esta forma:

```text
https://assets.rendermite.dev/icons/{version}/items/minecraft/{item}.webp
```

El manifiesto primario del proveedor,
[`versions.json`](https://assets.rendermite.dev/versions.json), fue consultado
el 2 de diciembre de 2026 y enumera `26.1`, `26.1.1`, `26.1.2`, `26.2` y
`26.3`, entre otras. Se verificó una respuesta `200 image/webp` para:

```text
https://assets.rendermite.dev/icons/26.1/items/minecraft/diamond_sword.webp
```

El endpoint es un icono de inventario, apropiado para sugerencias, inventario
de recetas y resultados. El proyecto lo solicita con la versión activa del
catálogo. No cargar todo el catálogo por anticipado; se insertan imágenes
remotas solo para elementos visibles y se ocultan si no cargan.

## 2. Imágenes de criaturas: mc-api

La documentación OpenAPI primaria está publicada en
[`/v1/openapi.json`](https://mc-api.bisai.dev/v1/openapi.json). Define:

```http
GET https://mc-api.bisai.dev/v1/mobs/{id}/image.png?size=80
```

La respuesta es un render PNG de la entidad. La descripción dice que el modelo
real y sus texturas se renderizan desde el asset export; los parámetros
documentados incluyen tamaño, cámara y variante. Se verificó `200 image/png`
para la ruta del creeper el 2 de diciembre de 2026. La respuesta observada
incluía caché pública de 24 horas.

La especificación consultada no define parámetro para fijar una versión
histórica. Por ello, el aspecto de un mob podría no representar exactamente la
versión de datos 26.1. Además, la documentación general indica presupuesto por
créditos y un coste estándar para renders; aunque la descripción OpenAPI del
endpoint lo etiqueta “credit-free”, confirmar límites/coste efectivo antes de
un uso de producción o de alto tráfico. La UI no debe depender del render para
permitir jugar.

## 3. Avatar: MCHeads

La integración usa una dirección por UUID:

```text
https://mc-heads.net/avatar/{uuid}/64
```

El UUID se obtiene de la consulta pública de perfil Minecraft Services. Esto
solo confirma que el perfil existe; no acredita que el visitante sea dueño de
la cuenta. Si falla el lookup o la imagen, el jugador conserva un avatar
genérico y puede continuar.

## 4. Alternativas y derechos

- [PrismarineJS minecraft-assets](https://github.com/PrismarineJS/minecraft-assets)
  es un dataset/paquete versionado, no un API de imágenes hospedado. Usarlo
  implicaría servir archivos propios y revisar los derechos del contenido
  gráfico.
- [mcitemgallery](https://mcitemgallery.com/docs/) ofrece otra opción de
  iconos/versiones, pero no sustituye al proveedor de criaturas.
- La licencia abierta del código de un renderer o repositorio de datos no
  demuestra que las texturas originales tengan esa licencia.

## Referencias primarias

- [Rendermite: hosted icons](https://github.com/nodecraft/rendermite/blob/main/docs/hosted-icons.md)
- [Rendermite: versiones publicadas](https://assets.rendermite.dev/versions.json)
- [mc-api: OpenAPI](https://mc-api.bisai.dev/v1/openapi.json)
- [mc-api: documentación](https://mc-api.bisai.dev/docs)
- [Minecraft Usage Guidelines](https://www.minecraft.net/en-us/usage-guidelines)
