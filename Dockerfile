# Una sola imagen de Python para los tres servicios de Python del compose:
# la API simulada, el proceso de carga (pipeline) y la API de consulta.
# Cada servicio cambia solo el comando que ejecuta.
FROM python:3.12-slim

WORKDIR /app

# Primero las dependencias: si no cambian, Docker reutiliza esta capa y no las reinstala.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
