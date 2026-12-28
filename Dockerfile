FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VOCAB_DATA_DIR=/data

WORKDIR /app
RUN mkdir /data && chown 10001:10001 /data
COPY main.py ./
COPY vocab_trainer/ ./vocab_trainer/
COPY web/ ./web/

USER 10001:10001
EXPOSE 8004
CMD ["python", "main.py", "--container"]
