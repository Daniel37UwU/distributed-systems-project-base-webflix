# Proyecto: Escenario 09 — Webflix (DDJNE)

Prototipo de procesamiento distribuido y reproducible de archivos sintéticos inspirado en pipelines de preparación de medios, implementado con un **Coordinador** y hasta **3 Workers** independientes comunicados por HTTP/JSON dentro de Docker Compose.

## Problema que resolveré
Un equipo de ingeniería de medios (Webflix) necesita procesar lotes heterogéneos de archivos (4 clips de 1 MB y 4 clips de 6 MB) aplicando una transformación determinista (compresión `gzip` bloque por bloque y verificación de integridad `SHA-256`). El reto consiste en procesar lotes de forma reproducible, medir cuándo el paralelismo compensa el costo de red y evitar que una interrupción silenciosa deje archivos corruptos sin detectar.

## Por qué distribuir
- **Alternativa centralizada razonable:** Un único proceso local (`src/local_runner.py`) que lee los archivos secuencialmente desde disco y los comprime sin serialización ni red. En nuestra línea base procesó los 8 archivos (28 MB) en **1033.05 ms**.
- **Qué necesidad resuelve la distribución:** Permite escalar el cómputo de archivos independientes en paralelo entre múltiples nodos (`worker-1`, `worker-2`, `worker-3`) y aislar fallos parciales: si un nodo se interrumpe a mitad de una transferencia, los demás trabajadores continúan y el Coordinador registra exactamente qué archivo quedó `INCOMPLETO` (`HTTP 207`).

## Cómo ejecutar

1. **Levantar la arquitectura distribuida (Coordinador + 3 Workers):**
   ```bash
   make up
   ```

2. **Ejecutar pruebas automatizadas (`unittest`):**
   ```bash
   make test
   ```

3. **Ejecutar la batería de experimentos (línea base, 1w, 2w, 3w y fallo controlado):**
   ```bash
   make bench
   ```

4. **Limpiar contenedores y salidas temporales:**
   ```bash
   make clean
   ```

## Evidencia
Las mediciones completas se registran en `experiments/experiment-log.csv` y se validan con `tests/test_webflix.py` (`3 tests OK`):

| Ejecución | Modo | Workers | Tiempo total | Resultado |
| --- | --- | --- | --- | --- |
| Línea base centralizada | Centralizado local | 1 | `1033.05 ms` | `8/8 COMPLETADO` |
| Distribuido 1 worker | Distribuido HTTP | 1 | `2498.64 ms` | `8/8 COMPLETADO` |
| Distribuido 2 workers | Distribuido HTTP | 2 | `1529.81 ms` | `8/8 COMPLETADO` |
| Distribuido 3 workers | Distribuido HTTP | 3 | `782.49 ms` | `8/8 COMPLETADO` |
| Fallo controlado | Distribuido HTTP | 3 | `677.77 ms` | `7 COMPLETADO, 1 INCOMPLETO (HTTP 207)` |

**Conclusiones de las mediciones:**
- **Costo de red vs. paralelismo:** Con 1 solo worker remoto el tiempo sube de `1033.05 ms` a `2498.64 ms` por el costo de codificación Base64 y transferencia HTTP. Al escalar a 2 workers baja a `1529.81 ms`, y con 3 workers (`782.49 ms`) supera al proceso local en un **24.2 %**.
- **Determinismo e integridad:** Todas las corridas producen exactamente las mismas huellas `SHA-256` (`mtime=0` en `gzip`), y ante la caída simulada de `clip_04_escena2.bin`, el sistema responde `207 Multi-Status` registrando el trabajo incompleto sin detener los demás nodos.

## Límites y tradeoffs
- **Overhead de serialización Base64/JSON:** Enviar archivos binarios dentro de payloads JSON incrementa ~33 % el volumen transferido en memoria y red.
- **Reparto *round-robin* estático:** Asignar archivos por turno fijo puede generar desbalanceo temporal cuando los archivos tienen distintos tamaños.
- **Fuera de alcance:** Reintento automático de tareas `INCOMPLETO` hacia otro worker saludable y almacenamiento distribuido persistente.

## Documentación complementaria
- `architecture.md`: Diagrama de nodos, tabla de códigos HTTP (`200`, `207`, `400/422`, `404`, `502`), ciclo de estados y recorrido remoto.
- `decisions/decision-record.md`: Registro de decisiones técnicas y comparación contra la alternativa centralizada.
- `tests/test-plan.md`: Plan de pruebas y pasos de reproducibilidad.
- `AI_USAGE.md`: Declaración del apoyo de IA y verificación propia.