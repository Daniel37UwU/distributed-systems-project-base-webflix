import gzip
import hashlib
import io
import json
import os
import time

BLOQUE_BYTES = 512 * 1024  # 512 KB

def procesar_archivo(ruta_origen, dir_salida):
    inicio = time.perf_counter()
    nombre = os.path.basename(ruta_origen)
    hasher_origen = hashlib.sha256()
    buffer_gz = io.BytesIO()
    bloques = 0

    with open(ruta_origen, "rb") as f_in, gzip.GzipFile(
        filename="", mode="wb", fileobj=buffer_gz, compresslevel=6, mtime=0
    ) as gz_out:
        while True:
            bloque = f_in.read(BLOQUE_BYTES)
            if not bloque:
                break
            hasher_origen.update(bloque)
            gz_out.write(bloque)
            bloques += 1

    datos_gz = buffer_gz.getvalue()
    sha256_resultado = hashlib.sha256(datos_gz).hexdigest()

    os.makedirs(dir_salida, exist_ok=True)
    ruta_destino = os.path.join(dir_salida, f"{nombre}.gz")
    with open(ruta_destino, "wb") as f_out:
        f_out.write(datos_gz)

    duracion_ms = round((time.perf_counter() - inicio) * 1000, 2)
    return {
        "archivo": nombre,
        "estado": "COMPLETADO",
        "nodo": "local-single-process",
        "bloques": bloques,
        "sha256_origen": hasher_origen.hexdigest(),
        "sha256_resultado": sha256_resultado,
        "duracion_ms": duracion_ms,
    }

def ejecutar_lote_local(dir_entrada="data/entrada", dir_salida="data/salida_local"):
    inicio_lote = time.perf_counter()
    archivos = sorted(f for f in os.listdir(dir_entrada) if f.endswith(".bin"))
    resultados = []
    for nombre in archivos:
        res = procesar_archivo(os.path.join(dir_entrada, nombre), dir_salida)
        resultados.append(res)

    duracion_total_ms = round((time.perf_counter() - inicio_lote) * 1000, 2)
    reporte = {
        "modo": "centralizado",
        "workers": 1,
        "total_archivos": len(resultados),
        "completados": len(resultados),
        "incompletos": 0,
        "duracion_total_ms": duracion_total_ms,
        "resultados": resultados,
    }
    os.makedirs(dir_salida, exist_ok=True)
    with open(os.path.join(dir_salida, "manifiesto_local.json"), "w", encoding="utf-8") as f:
        json.dump(reporte, f, indent=2)
    return reporte

if __name__ == "__main__":
    rep = ejecutar_lote_local()
    print(f"Centralizado completado: {rep['completados']}/{rep['total_archivos']} en {rep['duracion_total_ms']} ms")