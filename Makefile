.PHONY: up down seed eval

up:
	docker compose up --build -d

down:
	docker compose down

seed:
	docker compose exec -T postgres psql -U $${POSTGRES_USER:-sentinel} -d $${POSTGRES_DB:-sentinel} -f /dev/stdin < db/seed/seed.sql

eval:
	docker compose exec -T agent python -m eval.runner
