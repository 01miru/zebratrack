"""WSGI config for Django project."""

import os
import sys

sys.path.append(os.getcwd())
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"

from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
