"""WSGI 入口：部署时由 Gunicorn 加载（产品方案 3.1 节）。"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sports_event_ms.settings")

application = get_wsgi_application()
