.PHONY: dev test lint fmt verify deploy-files texts texts-ready clips
E2E := docker compose -f tests/e2e/compose.yaml

dev: texts-ready ; DEBUG=true uv run python manage.py migrate && DEBUG=true uv run honcho start
test: texts-ready ; uv run pytest
lint: ; uv run ruff check . && uv run ruff format --check .
fmt: ; uv run ruff check --fix . && uv run ruff format .
texts: ; DEBUG=true uv run python manage.py makemessages -l nl --no-location --no-wrap -i .venv
texts-ready: ; @DEBUG=true uv run python manage.py compilemessages -i .venv -v0
deploy-files:
	@for file in deploy/*/compose.yml; do \
	DJANGO_SECRET_KEY=x TELEGRAM_BOT_TOKEN=x OIDC_CLIENT_SECRET=x WOONALERT_DOMAIN=example.com \
	docker compose -f $$file config -q || exit 1; done
	docker run --rm -e WOONALERT_DOMAIN=example.com -v "$(CURDIR)/deploy/caddy:/etc/caddy:ro,z" caddy:2 \
	caddy validate --config /etc/caddy/Caddyfile
verify:
	@$(E2E) down -v --remove-orphans
	@$(E2E) up --build -d && uv run pytest -m e2e -v; status=$$?; \
	[ $$status -eq 0 ] || $(E2E) logs --tail 80; \
	$(E2E) down -v; exit $$status
clips: # needs pnpm, and img2webp and cwebp from the webp package
	cd docs && pnpm install --frozen-lockfile && pnpm build
	cd clips && pnpm install --frozen-lockfile && pnpm exec playwright install chromium && node record.mjs
