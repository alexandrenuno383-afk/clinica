"""Aplicação Celery do projeto (M3): o worker corre `celery -A config worker`."""

import os
from logging.config import dictConfig

from celery import Celery
from celery.signals import setup_logging

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("clinica")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@setup_logging.connect
def _logs_iguais_aos_do_backend(**kwargs):
    # Sem isto o Celery instala os seus formatters e o worker deixa de escrever JSON
    from django.conf import settings

    dictConfig(settings.LOGGING)
