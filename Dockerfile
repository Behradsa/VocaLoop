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
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/health', timeout=3).close()"]
CMD ["python", "main.py", "--container"]
