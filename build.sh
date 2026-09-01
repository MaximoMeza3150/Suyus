#!/usr/bin/env bash
# Comando de BUILD en Render: instala dependencias y prepara los archivos estáticos.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
