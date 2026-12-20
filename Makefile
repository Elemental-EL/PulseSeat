.PHONY: up up-obs down test-backend lint schema types

PYTHON ?= python

up:
	docker compose up --build -d

up-obs:
	docker compose -f docker-compose.yml -f docker-compose.observability.yml up --build -d

down:
	docker compose -f docker-compose.yml -f docker-compose.observability.yml down --remove-orphans

test-backend:
	cd backend && $(PYTHON) -m pytest --cov=src

lint:
	cd backend && $(PYTHON) -m ruff check . && $(PYTHON) -m ruff format --check . && $(PYTHON) -m mypy src
	cd frontend && npm run lint && npx tsc --noEmit

schema:
	$(PYTHON) backend/manage.py spectacular --color --file docs/openapi/schema.yaml

types:
	cd frontend && npx openapi-typescript ../docs/openapi/schema.yaml -o src/types/api.ts
