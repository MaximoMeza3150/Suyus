#!/usr/bin/env bash
# Comando de START en Render: prepara la base y levanta el servidor.
# Se hace aquí (y no en el build) porque los discos persistentes de Render
# solo están montados cuando el servicio ya está en ejecución.
set -o errexit

python manage.py migrate --no-input
python manage.py cargar_banco --solo-si-vacio
python manage.py crear_demo
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
