.PHONY: help data local up test bench clean

help:
	@echo "Comandos disponibles — Webflix (DDJNE):"
	@echo "  make up     - Construye y levanta coordinator + 3 workers en Docker"
	@echo "  make test   - Ejecuta las pruebas automatizadas (unittest)"
	@echo "  make bench  - Ejecuta los experimentos (local, 1w, 2w, 3w y fallo controlado)"
	@echo "  make clean  - Detiene contenedores y limpia salidas temporales"

data:
	python3 src/generar_lote.py

local: data
	python3 src/local_runner.py

up:
	docker compose up -d --build

test: data
	docker compose exec coordinator rm -rf /app/data/entrada /app/tests
	docker compose cp data/entrada coordinator:/app/data/entrada
	docker compose cp tests coordinator:/app/tests
	docker compose exec coordinator python /app/tests/test_webflix.py

bench: data
	docker compose exec coordinator python /app/src/benchmark.py local
	docker compose exec coordinator python /app/src/benchmark.py 1
	docker compose exec coordinator python /app/src/benchmark.py 2
	docker compose exec coordinator python /app/src/benchmark.py 3
	docker compose exec coordinator python /app/src/benchmark.py 3 clip_04_escena2.bin
	docker compose cp coordinator:/app/experiments/experiment-log.csv experiments/experiment-log.csv

clean:
	docker compose down --rmi local
	rm -rf data/salida_local/* data/salida_distribuida/*
