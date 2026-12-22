# O shared_task precisa da aplicação Celery carregada com o Django
from .celery import app as celery_app

__all__ = ["celery_app"]
