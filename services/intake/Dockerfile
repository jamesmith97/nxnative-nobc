FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app
COPY scripts/validate_source_manifest.py /app/validate_source_manifest.py
COPY services/intake/server.py /app/server.py
RUN useradd --system --uid 10001 app && mkdir -p /data/uploads && chown -R app:app /data
USER app
EXPOSE 8080
CMD ["python", "/app/server.py"]
