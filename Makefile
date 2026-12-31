.PHONY: dev test lint fmt verify texts texts-ready
E2E := docker compose -f tests/e2e/compose.yaml

dev: texts-ready ; DEBUG=true uv run python manage.py migrate && DEBUG=true uv run honcho start
test: texts-ready ; uv run pytest
lint: ; uv run ruff check . && uv run ruff format --check .
fmt: ; uv run ruff check --fix . && uv run ruff format .
texts: ; DEBUG=true uv run python manage.py makemessages -l nl --no-location --no-wrap -i .venv
texts-ready: ; @DEBUG=true uv run python manage.py compilemessages -i .venv -v0
verify:
	@$(E2E) down -v --remove-orphans
	@$(E2E) up --build -d && uv run pytest -m e2e -v; status=$$?; \
	[ $$status -eq 0 ] || $(E2E) logs --tail 80; \
	$(E2E) down -v; exit $$status
