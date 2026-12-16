import base64
import gzip
import hashlib
import io
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

BLOQUE_BYTES = 512 * 1024  # 512 KB
WORKER_NAME = os.environ.get("WORKER_NAME", "worker-local")

class WorkerHandler(BaseHTTPRequestHandler):
    def _responder_json(self, codigo, payload):
        cuerpo = json.dumps(payload).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path == "/salud":
            self._responder_json(200, {"estado": "activo", "nodo": WORKER_NAME})
        else:
            self._responder_json(404, {"error": "ruta_no_encontrada"})

    def do_POST(self):
        if self.path != "/procesar":
            self._responder_json(404, {"error": "ruta_no_encontrada"})
            return

        inicio = time.perf_counter()
        longitud = int(self.headers.get("Content-Length", 0))
        try:
            datos = json.loads(self.rfile.read(longitud).decode("utf-8"))
        except Exception:
            self._responder_json(400, {"error": "json_invalido"})
            return

        archivo = datos.get("archivo", "desconocido.bin")
        contenido_b64 = datos.get("contenido_b64", "")
        simular_fallo = bool(datos.get("simular_fallo", False))

        binario = base64.b64decode(contenido_b64)
        total_bloques = max(1, (len(binario) + BLOQUE_BYTES - 1) // BLOQUE_BYTES)
        mitad_bloques = max(1, total_bloques // 2)

        hasher_origen = hashlib.sha256()
        buffer_gz = io.BytesIO()
        bloques_procesados = 0

        with gzip.GzipFile(
            filename="", mode="wb", fileobj=buffer_gz, compresslevel=6, mtime=0
        ) as gz_out:
            for offset in range(0, len(binario), BLOQUE_BYTES):
                bloque = binario[offset : offset + BLOQUE_BYTES]
                hasher_origen.update(bloque)
                gz_out.write(bloque)
                bloques_procesados += 1

                if simular_fallo and bloques_procesados >= mitad_bloques:
                    # Cierra el socket abruptamente a mitad del procesamiento
                    self.connection.close()
                    return

        datos_gz = buffer_gz.getvalue()
        sha256_resultado = hashlib.sha256(datos_gz).hexdigest()
        duracion_ms = round((time.perf_counter() - inicio) * 1000, 2)

        self._responder_json(
            200,
            {
                "archivo": archivo,
                "estado": "COMPLETADO",
                "nodo": WORKER_NAME,
                "bloques": bloques_procesados,
                "sha256_origen": hasher_origen.hexdigest(),
                "sha256_resultado": sha256_resultado,
                "contenido_gz_b64": base64.b64encode(datos_gz).decode("ascii"),
                "duracion_ms": duracion_ms,
            },
        )

    def log_message(self, format, *args):
        return

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 8000))
    servidor = HTTPServer(("0.0.0.0", puerto), WorkerHandler)
    print(f"[{WORKER_NAME}] escuchando en puerto {puerto}...")
    servidor.serve_forever()