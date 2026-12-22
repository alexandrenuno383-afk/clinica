"""Settings partilhados por todos os ambientes · settings shared by every environment.

PT: tudo o que é igual em dev, test e prod vive aqui; o que muda vem do ambiente
(`.env`, nunca no git). EN: everything identical across dev, test and prod lives
here; whatever differs comes from the environment (`.env`, never in git).
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    # apps do projeto · project apps
    "accounts",
    "core",
    "clinica",
]

MIDDLEWARE = [
    # CORS primeiro: tem de responder ao preflight antes dos outros middlewares
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Ficha 06: no fim, para medir a vista e já conhecer o utilizador autenticado
    "core.middleware.RequestLogMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}

# Modelo de utilizador próprio desde o primeiro dia · custom user model from day one
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Argon2 primeiro; o PBKDF2 fica para validar hashes antigos (migrados no próximo login)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

# Mensagens de validação do Django e do DRF em português (a SPA mostra-as ao lado dos campos)
LANGUAGE_CODE = "pt-pt"
# Guarda-se em UTC (USE_TZ); as regras de horário (9h–19h) usam a hora de Lisboa
TIME_ZONE = "Europe/Lisbon"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# API REST (Django REST Framework)
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    # JWT para a SPA; sessão para o admin e a Browsable API (por esta ordem)
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Fechado por omissão: cada vista que abre tem de o dizer explicitamente
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # auth: login (força bruta); registo: criação de contas por anónimos
    "DEFAULT_THROTTLE_RATES": {
        "auth": "10/minute",
        "registo": "10/hour",
        "assistente": "10/hour",
    },
    # Erros no formato RFC 9457 (application/problem+json)
    "EXCEPTION_HANDLER": "core.exceptions.problem_details_handler",
}

# Assistente de agenda: a chave é configurada só no ambiente do backend.
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-3.5-flash-lite")

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}

# ---------------------------------------------------------------------------------------
# M3 — Redis: broker do Celery e cache partilhada pelos processos do Gunicorn
#   Sem REDIS_URL (dev e testes) a cache fica em memória e as tarefas correm no próprio
#   processo (eager): desenvolver e testar não exige Redis nem worker.
# ---------------------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": f"{REDIS_URL}/1",
        }
    }
CELERY_BROKER_URL = f"{REDIS_URL}/0" if REDIS_URL else "memory://"
CELERY_TASK_ALWAYS_EAGER = not REDIS_URL
CELERY_TASK_IGNORE_RESULT = True  # o resultado que interessa está na tabela Aviso
CELERY_TASK_ACKS_LATE = True  # um worker que morre a meio não perde a tarefa
CELERY_TIMEZONE = TIME_ZONE
# Com o Redis em baixo, o pedido HTTP desiste ao fim de poucos segundos e responde na mesma:
# o aviso continua pendente na base de dados e a tarefa periódica volta a pô-lo na fila
CELERY_TASK_PUBLISH_RETRY = False
CELERY_BROKER_TRANSPORT_OPTIONS = {"socket_connect_timeout": 2, "socket_timeout": 5}
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BEAT_SCHEDULE = {
    "reenfileirar-avisos-pendentes": {
        "task": "clinica.tasks.reenfileirar_avisos_pendentes",
        "schedule": timedelta(minutes=5),
    },
}

DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Clínica <clinica@clinica.example>")
EMAIL_TIMEOUT = 10

# CORS: só as origens da lista (a SPA do Vite em dev); nunca CORS_ALLOW_ALL_ORIGINS
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:5173"])
CORS_URLS_REGEX = r"^/api/.*$"

SPECTACULAR_SETTINGS = {
    "TITLE": "API da clínica veterinária",
    "DESCRIPTION": "DWFA 2026/27 · ISLA Gaia · M1",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # O mesmo enum aparece como `estado` no pagamento e como `pagamento_estado`
    # na consulta; fixa um nome único no schema e no cliente OpenAPI gerado.
    "ENUM_NAME_OVERRIDES": {
        "PagamentoEstadoEnum": "clinica.models.Pagamento.Estado",
    },
    # O Swagger guarda o token entre recargas da página
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True},
}

# ---------------------------------------------------------------------------------------
# Ficha 06 (Aula 09) — logs: tudo para o stdout; quem os guarda é a plataforma (Docker, Loki)
#   LOG_JSON=true  → uma linha de JSON por evento (o valor por omissão: produção)
#   LOG_JSON=false → texto legível; é o que dev.py usa, salvo LOG_JSON=true no .env
# ---------------------------------------------------------------------------------------
LOG_JSON = env.bool("LOG_JSON", default=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "core.logs.JsonFormatter"},
        "text": {
            "()": "core.logs.TextFormatter",
            "fmt": "{asctime} {levelname:<7} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json" if LOG_JSON else "text",
        },
    },
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
    "loggers": {
        # o runserver já escreve uma linha por pedido; o nosso middleware diz mais
        "django.server": {"level": "WARNING"},
    },
}
