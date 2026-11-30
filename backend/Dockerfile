FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TURBOCHAT_DATA_DIR=/data

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY *.py ./
RUN useradd --create-home app && mkdir /data && chown app /data
USER app
VOLUME /data

EXPOSE 8000
# Dans le conteneur on écoute sur toutes les interfaces ; c'est docker-compose
# qui limite la publication du port à 127.0.0.1.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
