FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim
LABEL org.opencontainers.image.source="https://github.com/DiegoHeer/woonalert"
RUN apt-get update && apt-get install -y --no-install-recommends gettext && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATABASE_PATH=/data/app.sqlite3
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY . .
RUN DJANGO_SECRET_KEY=build DATABASE_PATH=/tmp/build.sqlite3 sh -c "python manage.py compilemessages -i .venv && python manage.py collectstatic --noinput -v0"
RUN useradd --uid 1000 --create-home app && install -d -o app -g app /data
USER app
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --start-interval=2s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz', timeout=4)"]
ENTRYPOINT ["./entrypoint.sh"]
