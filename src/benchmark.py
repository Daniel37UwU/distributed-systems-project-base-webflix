import csv
import datetime
import json
import os
import sys
import urllib.error
import urllib.request

from local_runner import ejecutar_lote_local

COORDINATOR_URL = os.environ.get("COORDINATOR_URL", "http://localhost:8080/lotes")
CSV_PATH = "experiments/experiment-log.csv"

def llamar_lote(workers=3, fallar_en=None):
    payload = {"workers": workers}
    if fallar_en:
        payload["fallar_en"] = fallar_en

    req = urllib.request.Request(
        COORDINATOR_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))

def registrar_csv(etiqueta, status_http, reporte):
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
    existe = os.path.exists(CSV_PATH)
    segundos = max(reporte["duracion_total_ms"] / 1000.0, 0.0001)
    throughput = round(reporte["completados"] / segundos, 2)

    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not existe:
            writer.writerow([
                "timestamp",
                "ejecucion",
                "modo",
                "workers",
                "http_status",
                "completados",
                "incompletos",
                "duracion_total_ms",
                "throughput_arch_s",
            ])
        writer.writerow([
            datetime.datetime.now(datetime.timezone.utc).isoformat(),
            etiqueta,
            reporte["modo"],
            reporte["workers"],
            status_http,
            reporte["completados"],
            reporte["incompletos"],
            reporte["duracion_total_ms"],
            throughput,
        ])

def imprimir_reporte(status_http, reporte):
    print(
        f"HTTP {status_http} | Modo: {reporte['modo']} | Workers: {reporte['workers']} | "
        f"Tiempo total: {reporte['duracion_total_ms']} ms"
    )
    print(f"Completados: {reporte['completados']} / {reporte['total_archivos']} | Incompletos: {reporte['incompletos']}")
    for r in reporte["resultados"]:
        if r["estado"] == "COMPLETADO":
            print(f"  [OK] {r['archivo']} -> {r['nodo']} | SHA={r['sha256_resultado'][:12]}...")
        else:
            print(f"  [INCOMPLETO] {r['archivo']} -> {r['nodo']} | {r.get('error', 'fallo')}")

if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "3"
    fallar_en = sys.argv[2] if len(sys.argv) > 2 else None

    if arg == "local":
        reporte = ejecutar_lote_local()
        status_http = 200
        etiqueta = "run-centralizado"
    else:
        num_workers = int(arg)
        status_http, reporte = llamar_lote(workers=num_workers, fallar_en=fallar_en)
        etiqueta = f"run-fallo-{num_workers}w" if fallar_en else f"run-distribuido-{num_workers}w"

    imprimir_reporte(status_http, reporte)
    registrar_csv(etiqueta, status_http, reporte)