"""Punto de entrada WSGI para servidores web síncronos."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'minecraftdle.settings')

application = get_wsgi_application()
