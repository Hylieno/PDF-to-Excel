FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
WORKDIR /srv
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check && mkdir -p /data && chown 10001:10001 /data && chmod 700 /data
COPY app.py .
COPY tables tables
COPY templates templates
COPY static static
COPY tests tests
USER 10001:10001
RUN python -m unittest discover -s tests -v
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "65", "--umask", "63", "app:create_app()"]
