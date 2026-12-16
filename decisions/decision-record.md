# Decisión: Granularidad por archivo completo y transferencia explícita por red

- Fecha: 2026-12-15
- Estado: aceptada

## Contexto
Webflix necesita procesar un lote heterogéneo de 8 archivos sintéticos (4 clips de 1 MB y 4 clips de 6 MB; 28 MB en total) aplicando una transformación determinista (compresión `gzip` bloque por bloque + verificación de integridad `SHA-256`), midiendo cuándo el paralelismo compensa la transferencia por red y registrando trabajos incompletos ante interrupciones.

## Alternativa centralizada razonable
Un único proceso local (`src/local_runner.py`) que lee los archivos secuencialmente desde disco, los comprime y guarda el manifiesto sin serialización ni red. En nuestra línea base procesó los 8 archivos (28 MB) en **1033.05 ms**.

## Opciones consideradas
1. **Partir cada archivo grande en fragmentos (*chunks*) entre workers y reensamblar al final:** Maximiza el balanceo en archivos muy pesados, pero introduce complejidad de sincronización, ordenamiento y reconstrucción cuando ocurre un fallo parcial.
2. **Repartir archivos completos independientes por HTTP/JSON (`POST /procesar`):** Cada archivo es una unidad independiente; si un worker cae a mitad del flujo, solo ese archivo queda `INCOMPLETO` (`HTTP 207`) y la transferencia explícita permite medir el costo real de red frente al cómputo.

## Decisión y justificación
Se eligió la **Opción 2** (unidades por archivo completo enviadas por HTTP entre `coordinator` y `worker-1..3`, usando solo la librería estándar de Python 3.12). Esto evita dependencias externas, garantiza determinismo bit a bit (`mtime=0` en `gzip`) y permite observar claramente el punto de equilibrio entre red y paralelismo.

## Consecuencias y límites
- **Costo de transferencia vs. paralelismo:** Con 1 solo worker remoto el tiempo sube de `1033.05 ms` (local) a `2498.64 ms` por el costo de codificación Base64 y envío HTTP; al escalar a 2 workers baja a `1529.81 ms` y con 3 workers (`782.49 ms`) supera al proceso local en un **24.2 %**.
- **Reparto *round-robin* estático:** Asignar archivos por turno fijo puede producir desbalanceo temporal cuando hay pocos workers y tamaños distintos.
- **Fuera de alcance:** Reintento automático hacia otro worker saludable tras un fallo (actualmente se registra como `INCOMPLETO` para auditoría) y almacenamiento distribuido persistente.