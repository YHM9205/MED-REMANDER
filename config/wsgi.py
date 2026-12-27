
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()

from django.core.signals import request_started  # noqa: E402

from core.chatbot import warm_up  # noqa: E402

# On the first request, not at import: gunicorn --preload forks after import and would freeze the threads
request_started.connect(warm_up)
