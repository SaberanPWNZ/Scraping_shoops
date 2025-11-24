"""
Scraper Django application package.
"""

from __future__ import absolute_import, unicode_literals

# This will make sure the app is always imported when
# Django starts so that shared_task will use this app.
default_app_config = "scraper.apps.ScraperConfig"
