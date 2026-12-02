# Desplegar Minecraftdle en Render

Esta guía configura el servicio web Django de Minecraftdle con PostgreSQL y
WhiteNoise para los archivos estáticos. El proyecto vive en la carpeta
`minecraftdle/`, que debe ser la raíz del repositorio o el **Root Directory**
del servicio.

## 1. Preparar GitHub

1. Crea un repositorio en GitHub.
2. Inicializa Git desde la carpeta `minecraftdle/` si aún no lo hiciste.
3. Comprueba que `db.sqlite3`, `.env` y entornos virtuales no se suban. El
   `.gitignore` del proyecto ya los excluye.
4. Incluye los archivos del catálogo bajo `game/data/`; se necesitan para
   seleccionar los retos.
5. Haz push de la rama que conectarás a Render.

No subas claves ni otros secretos al repositorio.

## 2. Crear PostgreSQL

En el Dashboard de Render:

1. Crea una base de datos PostgreSQL en la región que usarás para el servicio.
2. Copia su **Internal Database URL** o vincula el servicio web a esa base
   para que Render inyecte `DATABASE_URL`.
3. Si la base y el servicio están en regiones distintas, revisa la latencia y
   los cargos de conexión antes de continuar.

El juego guarda el progreso del jugador en el navegador; PostgreSQL se usa
para los componentes de Django y permite conservar sus datos entre despliegues.

## 3. Crear el servicio web

En Render, elige **New > Web Service**, conecta el repositorio y configura:

| Opción | Valor |
|---|---|
| Runtime | Python |
| Root Directory | `minecraftdle` si el repositorio contiene la carpeta exterior; en otro caso, déjalo vacío |
| Build Command | `bash build.sh` |
| Start Command | `python -m gunicorn minecraftdle.wsgi:application --bind 0.0.0.0:$PORT` |

`build.sh` instala `requirements.txt`, reúne los estáticos con `collectstatic`
y aplica las migraciones. No se requiere marcarlo como ejecutable porque se
invoca mediante `bash`.

## 4. Configurar variables de entorno

En **Environment** del servicio, define:

| Variable | Valor |
|---|---|
| `DATABASE_URL` | URL interna de PostgreSQL, si no la vinculaste directamente. |
| `DJANGO_SECRET_KEY` | Genera un valor secreto en Render. Debe permanecer estable entre despliegues y todas las instancias. |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_ALLOWED_HOSTS` | Hostnames permitidos separados por comas, por ejemplo `minecraftdle.onrender.com`. No incluyas `https://`. |
| `MINECRAFT_DATA_VERSION` | Opcional; `26.1` es el valor predeterminado. |

La aplicación lee `DJANGO_SECRET_KEY` (no `SECRET_KEY`) y usa esa clave para
derivar los retos diarios. Cambiarla puede cambiar los objetivos compartidos.
Con `DJANGO_DEBUG=false`, Django también exige una clave no predeterminada.

## 5. Desplegar y comprobar

Inicia el deploy desde Render y revisa los logs del build. Deben completarse
la instalación de dependencias, `collectstatic` y las migraciones. Cuando el
servicio esté disponible, verifica:

- La página principal y los archivos CSS y JavaScript.
- Las rutas de la API y el flujo de juego.
- La ausencia de errores `DisallowedHost` o fallos de conexión a PostgreSQL.
- El sitio después de un nuevo deploy o reinicio.

Los archivos del catálogo están incluidos en el repositorio; no ejecutes la
actualización de datos durante cada build. El progreso actual se almacena en
`localStorage`, por lo que no se sincroniza entre navegadores ni dispositivos.

## Comandos útiles

Para comprobar localmente los mismos pasos de preparación, desde la raíz del
proyecto:

```bash
python -m pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --noinput
```

También puedes usar el shell del servicio en Render para administrar Django,
por ejemplo crear un usuario administrador con:

```bash
python manage.py createsuperuser
```

## Referencias

- [Render: Deploy a Django App](https://render.com/docs/deploy-django)
- [Django 6.1: How to manage static files](https://docs.djangoproject.com/en/6.1/howto/static-files/)
