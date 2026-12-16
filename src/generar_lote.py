import argparse
import hashlib
import json
import os
import random

NOMBRES_BASE = [
    "clip_01_intro.bin",
    "clip_02_escena1.bin",
    "clip_03_avance.bin",
    "clip_04_escena2.bin",
    "clip_05_resumen.bin",
    "clip_06_escena3.bin",
    "clip_07_creditos.bin",
    "clip_08_final.bin",
]

def generar_lote(dir_salida="data/entrada", pequenos=4, grandes=4, mb_pequeno=1, mb_grande=6, seed=42):
    os.makedirs(dir_salida, exist_ok=True)
    for f in os.listdir(dir_salida):
        if f.endswith(".bin") or f == "manifiesto_origen.json":
            os.remove(os.path.join(dir_salida, f))

    rng = random.Random(seed)
    tamanos = ([mb_pequeno * 1024 * 1024] * pequenos) + ([mb_grande * 1024 * 1024] * grandes)

    manifiesto = []
    for idx, tamano in enumerate(tamanos):
        nombre = NOMBRES_BASE[idx] if idx < len(NOMBRES_BASE) else f"clip_{idx + 1:02d}_extra.bin"
        ruta = os.path.join(dir_salida, nombre)
        patron = bytes(rng.getrandbits(8) for _ in range(65536))
        hasher = hashlib.sha256()
        escritos = 0
        with open(ruta, "wb") as f:
            while escritos < tamano:
                bloque = patron[: min(len(patron), tamano - escritos)]
                f.write(bloque)
                hasher.update(bloque)
                escritos += len(bloque)

        manifiesto.append({
            "archivo": nombre,
            "tamano_bytes": tamano,
            "sha256_origen": hasher.hexdigest(),
        })

    with open(os.path.join(dir_salida, "manifiesto_origen.json"), "w", encoding="utf-8") as f:
        json.dump(manifiesto, f, indent=2)

    total_mb = sum(m["tamano_bytes"] for m in manifiesto) / (1024 * 1024)
    print(f"Lote generado: {len(manifiesto)} archivos ({total_mb:.1f} MB) en {dir_salida}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generador determinista de lotes Webflix")
    parser.add_argument("--pequenos", type=int, default=4)
    parser.add_argument("--grandes", type=int, default=4)
    parser.add_argument("--mb-pequeno", type=int, default=1)
    parser.add_argument("--mb-grande", type=int, default=6)
    args = parser.parse_args()
    generar_lote(
        pequenos=args.pequenos,
        grandes=args.grandes,
        mb_pequeno=args.mb_pequeno,
        mb_grande=args.mb_grande,
    )