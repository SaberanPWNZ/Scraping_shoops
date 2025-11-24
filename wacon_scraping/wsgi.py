"""
WSGI config for wacon_scraping project.
"""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "wacon_scraping.settings")

application = get_wsgi_application()
