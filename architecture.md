# Arquitectura — Webflix (Escenario 09 - DDJNE)

```mermaid
flowchart LR
    client["Cliente / Benchmark"] -->|HTTP :8080 POST /lotes| coordinator["Coordinator :8080<br/>(Orquestador + Manifiesto)"]
    coordinator -->|HTTP :8000 POST /procesar| w1["worker-1 :8000"]
    coordinator -->|HTTP :8000 POST /procesar| w2["worker-2 :8000"]
    coordinator -->|HTTP :8000 POST /procesar| w3["worker-3 :8000"]
    w1 -.->|JSON + Gzip + SHA-256| coordinator
    w2 -.->|JSON + Gzip + SHA-256| coordinator
    w3 -.->|JSON + Gzip + SHA-256| coordinator
    coordinator --- disk[("Volumen /app/data<br/>entrada + salida_distribuida")]
```

Cada caja representa un **proceso aislado** en su propio contenedor Docker comunicado exclusivamente por red TCP/HTTP.
La alternativa centralizada (`src/local_runner.py`) ejecuta todo el pipeline en un único proceso secuencial leyendo y escribiendo directo en disco sin serialización ni red.

## La operación remota: `POST /lotes` (Coordinador)

**Entrada (JSON)**

```json
{
  "workers": 3,
  "fallar_en": "clip_04_escena2.bin"
}
```

- `workers`: número de nodos trabajadores activos a emplear (`1`, `2` o `3`).
- `fallar_en` *(opcional)*: nombre del archivo en el que se inyectará una interrupción abrupta a mitad del flujo de bloques para validar tolerancia a fallos parciales.

**Salidas y códigos HTTP observables**

| Código | Significado | Estado en el manifiesto | Acción del cliente / observabilidad |
| --- | --- | --- | --- |
| `200 OK` | Lote procesado por completo e íntegro (`incompletos: 0`) | Todos `COMPLETADO` | Verificar huellas `SHA-256` y métricas de latencia |
| `207 Multi-Status` | Éxito parcial: al menos un archivo falló o quedó truncado | Mezcla de `COMPLETADO` e `INCOMPLETO` | Inspeccionar campo `error` y reencolar solo los `INCOMPLETO` |
| `400 / 422` | Parámetros inválidos (ej. `workers` fuera de rango `1..3` o JSON malformado) | No se ejecuta el lote | Corregir payload de solicitud |
| `404 Not Found` | Endpoint inexistente (`{"error": "ruta_no_encontrada"}`) | Sin cambios | Verificar ruta (`/lotes` o `/estado`) |
| `502 / Timeout` | Worker caído o conexión cerrada abruptamente (`RemoteDisconnected`) | Archivo afectado marcado `INCOMPLETO` | El Coordinador aísla el fallo sin abortar el resto del lote |

**Consulta de estado (`GET /estado`):** Devuelve el reporte consolidado del último lote ejecutado con el estado individual de cada archivo, el worker que lo atendió (`worker-1`, `worker-2` o `worker-3`), duración de red/cómputo y huellas `SHA-256` de origen y destino.

## Operación interna: `POST /procesar` (Workers)

- **Entrada:** `{"archivo": "clip_01_intro.bin", "contenido_b64": "...", "simular_fallo": false}`
- **Transformación determinista:** El worker procesa el flujo en bloques de `512 KB`, calcula el `SHA-256` del binario original, comprime con `gzip` (`compresslevel=6`, `mtime=0` para eliminar marcas temporales variables) y calcula el `SHA-256` del `.gz` resultante.
- **Ciclo de estados por archivo:**
  1. `PENDIENTE`: Archivo listado en `data/entrada/` antes de despacharse.
  2. `PROCESANDO`: Enviado por HTTP al worker asignado mediante `ThreadPoolExecutor`.
  3. `COMPLETADO`: Respuesta `200 OK` recibida, archivo `.gz` escrito en `data/salida_distribuida/` y huella `SHA-256` registrada.
  4. `INCOMPLETO`: Excepción de red (`RemoteDisconnected`, `ConnectionError` o `Timeout`) antes de completar todos los bloques; nunca se escribe un archivo corrupto como válido.

## Recorrido de la operación remota
1. **Solicitud:** El cliente (`src/benchmark.py` o `make bench`) envía `POST /lotes` al puerto `8080` del `coordinator` indicando cuántos workers usar y si se simulará una interrupción.
2. **Validación y reparto paralelo:** El `coordinator` valida el parámetro `workers`, lee los 8 archivos de `data/entrada/` y los distribuye en paralelo mediante un grupo de hilos (`ThreadPoolExecutor`) aplicando reparto *round-robin* hacia `worker-1`, `worker-2` y `worker-3`.
3. **Transformación determinista:** Cada worker recibe su archivo en `POST /procesar`, ejecuta la compresión bloque por bloque con `mtime=0` y calcula ambas huellas `SHA-256`. Si `simular_fallo` está activo para ese archivo, interrumpe el proceso a mitad de los bloques cerrando el socket.
4. **Consolidación y respuesta:** El `coordinator` recoge cada resultado, persiste los `.gz` completados en `data/salida_distribuida/`, actualiza el manifiesto en memoria y responde `200 OK` (lote íntegro) o `207 Multi-Status` (lote con trabajos `INCOMPLETO` auditados).

## Descubrimiento y direccionamiento
- Todos los servicios corren como contenedores independientes dentro de la red bridge privada de Docker Compose (`distributed-systems-project-base-webflix_default`).
- El DNS interno de Docker resuelve automáticamente los nombres de servicio (`coordinator`, `worker-1`, `worker-2`, `worker-3`) a sus direcciones IP internas sin direcciones fijas en código.
- Solo `coordinator` expone el puerto `8080` hacia el host; `worker-1`, `worker-2` y `worker-3` escuchan únicamente en el puerto interno `8000` dentro de la red privada.