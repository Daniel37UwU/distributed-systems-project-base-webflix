# Uso de herramientas de IA

## Apoyo utilizado
Se utilizó un asistente de IA para comprender los requisitos del escenario Webflix, estructurar la arquitectura Coordinador-Workers en Python estándar sin dependencias externas y automatizar los flujos de prueba.

## Verificación propia
- Ejecuté personalmente la generación del lote sintético (`make data`) y la línea base centralizada (`make local`).
- Levanté los 4 contenedores con `make up` (`docker compose up -d --build`) y ejecuté la batería completa de mediciones con `make bench` (`1`, `2` y `3` workers más el fallo controlado `HTTP 207`).
- Validé el determinismo verificando que los códigos `SHA-256` de salida coincidieran entre corridas y ejecuté la suite `make test` (`3 tests OK`).

## Decisiones que asumo
- Elegir Python 3.12 con librería estándar (`http.server`, `gzip`, `hashlib`, `concurrent.futures`) para mantener el sistema transparente y sin dependencias externas.
- Repartir archivos completos por HTTP/JSON en lugar de volúmenes compartidos para medir el costo real de transferencia por red frente al paralelismo.
- Usar `mtime=0` en la cabecera `gzip` para garantizar determinismo bit a bit en el archivo comprimido resultante.