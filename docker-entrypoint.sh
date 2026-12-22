#!/bin/sh
set -eu

# As migrações correm aqui (só o backend usa este script; o worker espera que ele fique
# saudável), por isso um clone limpo arranca sem passos manuais
python manage.py migrate --noinput
python manage.py collectstatic --noinput

# Sem --access-logfile: a linha por pedido é a do RequestLogMiddleware, em JSON
exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers 3 \
  --timeout 60 \
  --error-logfile -
