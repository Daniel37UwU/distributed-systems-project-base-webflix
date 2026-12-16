# Plan de pruebas — Webflix (DDJNE)

| Escenario | Preparación | Acción | Resultado esperado | Evidencia |
| --- | --- | --- | --- | --- |
| Operación normal | Levantar servicios con `make up` (3 workers) y lote de 8 archivos en `data/entrada/` | Ejecutar `make test` o `POST /lotes` con `{"workers": 3}` | HTTP `200`, `8/8 COMPLETADO` (`782.49 ms`) y huellas `SHA-256` idénticas entre corridas | `test_01_transformacion_es_determinista` y `test_02_lote_distribuido_normal` (`OK`) |
| Error conocido | Servicios activos en Docker Compose | Consultar ruta inexistente `GET /no-existe` | HTTP `404` con JSON `{"error": "ruta_no_encontrada"}` | Validado en `WorkerHandler` y `CoordinatorHandler` |
| Fallo controlado | Levantar servicios con `make up` (3 workers) | Ejecutar `POST /lotes` con `{"workers": 3, "fallar_en": "clip_04_escena2.bin"}` | HTTP `207`, `7/8 COMPLETADO` y `clip_04_escena2.bin` registrado como `INCOMPLETO` (`RemoteDisconnected`) | `test_03_fallo_controlado_registra_incompleto` (`OK`) y `run-05-fallo-3w` |
| Alternativa centralizada | Lote generado con `make data` (`python3 src/generar_lote.py`) | Ejecutar `make local` o `benchmark.py local` | Procesamiento secuencial en 1 proceso sin red (`1033.05 ms`) como línea base | `run-01-centralizado` en `experiments/experiment-log.csv` |

## Reproducibilidad
- **Entorno y versiones:** Python 3.12 (`python:3.12-alpine` y Dev Container Python 3.12.11), Docker Compose v2.40.3.
- **Datos sintéticos:** Generados deterministamente con `make data` (`seed=42`, 4 archivos de 1 MB y 4 de 6 MB; 28 MB en total).
- **Comandos:** `make up`, `make test` y `make bench`.
- **Cómo limpiar el estado:** `make clean` (`docker compose down --rmi local` y limpieza de `data/salida_local/` y `data/salida_distribuida/`).