import base64
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

WORKERS_DISPONIBLES = [
    ("worker-1", "http://worker-1:8000/procesar"),
    ("worker-2", "http://worker-2:8000/procesar"),
    ("worker-3", "http://worker-3:8000/procesar"),
]

ULTIMO_REPORTE = {"mensaje": "Aun no se ha ejecutado ningun lote"}

def enviar_a_worker(nombre_archivo, ruta_archivo, worker_nombre, worker_url, simular_fallo):
    inicio = time.perf_counter()
    with open(ruta_archivo, "rb") as f:
        contenido_b64 = base64.b64encode(f.read()).decode("ascii")

    payload = json.dumps({
        "archivo": nombre_archivo,
        "contenido_b64": contenido_b64,
        "simular_fallo": simular_fallo,
    }).encode("utf-8")

    req = urllib.request.Request(
        worker_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            cuerpo = json.loads(resp.read().decode("utf-8"))
            cuerpo["latencia_total_ms"] = round((time.perf_counter() - inicio) * 1000, 2)
            return cuerpo
    except Exception as exc:
        return {
            "archivo": nombre_archivo,
            "estado": "INCOMPLETO",
            "nodo": worker_nombre,
            "error": f"Interrupción o fallo de conexión: {type(exc).__name__}",
            "latencia_total_ms": round((time.perf_counter() - inicio) * 1000, 2),
        }

class CoordinatorHandler(BaseHTTPRequestHandler):
    def _responder_json(self, codigo, payload):
        cuerpo = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path == "/estado":
            self._responder_json(200, ULTIMO_REPORTE)
        elif self.path == "/salud":
            self._responder_json(200, {"estado": "activo", "nodo": "coordinator"})
        else:
            self._responder_json(404, {"error": "ruta_no_encontrada"})

    def do_POST(self):
        global ULTIMO_REPORTE
        if self.path != "/lotes":
            self._responder_json(404, {"error": "ruta_no_encontrada"})
            return

        longitud = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(longitud).decode("utf-8")) if longitud > 0 else {}
        except Exception:
            self._responder_json(400, {"error": "json_invalido"})
            return

        num_workers = body.get("workers", 3)
        if not isinstance(num_workers, int) or num_workers < 1 or num_workers > len(WORKERS_DISPONIBLES):
            self._responder_json(422, {"error": "workers_debe_estar_entre_1_y_3"})
            return

        fallar_en = body.get("fallar_en")
        dir_entrada = "data/entrada"
        dir_salida = "data/salida_distribuida"
        os.makedirs(dir_salida, exist_ok=True)

        archivos = sorted(f for f in os.listdir(dir_entrada) if f.endswith(".bin"))
        workers_activos = WORKERS_DISPONIBLES[:num_workers]

        inicio_lote = time.perf_counter()
        tareas = []
        with ThreadPoolExecutor(max_workers=len(archivos) or 1) as pool:
            for idx, nombre in enumerate(archivos):
                w_nombre, w_url = workers_activos[idx % num_workers]
                simular = (nombre == fallar_en)
                futuro = pool.submit(
                    enviar_a_worker,
                    nombre,
                    os.path.join(dir_entrada, nombre),
                    w_nombre,
                    w_url,
                    simular,
                )
                tareas.append(futuro)

            resultados = [t.result() for t in tareas]

        completados = 0
        incompletos = 0
        for res in resultados:
            if res.get("estado") == "COMPLETADO":
                completados += 1
                gz_bytes = base64.b64decode(res.pop("contenido_gz_b64"))
                with open(os.path.join(dir_salida, f"{res['archivo']}.gz"), "wb") as f_out:
                    f_out.write(gz_bytes)
            else:
                incompletos += 1

        duracion_total_ms = round((time.perf_counter() - inicio_lote) * 1000, 2)
        codigo_http = 200 if incompletos == 0 else 207

        ULTIMO_REPORTE = {
            "modo": "distribuido",
            "workers": num_workers,
            "total_archivos": len(resultados),
            "completados": completados,
            "incompletos": incompletos,
            "duracion_total_ms": duracion_total_ms,
            "resultados": resultados,
        }
        self._responder_json(codigo_http, ULTIMO_REPORTE)

    def log_message(self, format, *args):
        return

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 8080))
    servidor = HTTPServer(("0.0.0.0", puerto), CoordinatorHandler)
    print(f"[coordinator] escuchando en puerto {puerto}...")
    servidor.serve_forever()