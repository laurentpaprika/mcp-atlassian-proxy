FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src/ ./src/

# Par défaut Flask écoute sur 5000, mais on peut surcharger via env
ENV FLASK_APP=src/app.py

CMD ["python", "src/app.py"]
