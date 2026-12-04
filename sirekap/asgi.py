"""ASGI config for SiRekap project."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sirekap.settings")

application = get_wsgi_application()
