"""Punto de entrada ASGI para ejecutar Minecraftdle de forma asíncrona."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'minecraftdle.settings')

application = get_asgi_application()
