#!/usr/bin/env python3
"""Muestrea catálogo a baja frecuencia para observar escalado y rollout."""
import argparse
import statistics
import time

from cliente_prueba import peticion
from configuracion import leer_entorno


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", "--base-url", dest="url", default="http://localhost:8080")
    parser.add_argument("--peticiones", type=int, default=60)
    parser.add_argument("--intervalo", type=float, default=1.0)
    args = parser.parse_args()
    if not 1 <= args.peticiones <= 600 or args.intervalo < 0.5:
        raise SystemExit("Usa entre 1 y 600 peticiones y un intervalo de al menos 0.5 s.")
    valores = leer_entorno()
    estado, usuario, _, _ = peticion(args.url, "/api/auth/login/", "POST", {"correo": valores["DEMO_ADMIN_EMAIL"], "contrasena": valores["DEMO_ADMIN_PASSWORD"]})
    if estado != 200:
        raise SystemExit("No se pudo iniciar sesión; HTTP " + str(estado))
    tiempos = []
    estados = {}
    instancias = {}
    for numero in range(args.peticiones):
        inicio = time.perf_counter()
        estado, _, headers, rid = peticion(args.url, "/api/catalogo/productos/?por_pagina=1", token=usuario["token"])
        milisegundos = (time.perf_counter() - inicio) * 1000
        tiempos.append(milisegundos)
        estados[estado] = estados.get(estado, 0) + 1
        instancia = headers.get("x-instance-id", "sin-identificador")
        instancias[instancia] = instancias.get(instancia, 0) + 1
        print(f"{numero + 1:03d} HTTP {estado} {milisegundos:8.1f} ms instancia={instancia} request_id={rid}", flush=True)
        if numero + 1 < args.peticiones:
            time.sleep(args.intervalo)
    ordenados = sorted(tiempos)
    p95 = ordenados[min(len(ordenados) - 1, int(len(ordenados) * 0.95))]
    print("\nEstados:", estados)
    print("Solicitudes por instancia observada:", instancias)
    print(f"Promedio: {statistics.mean(tiempos):.1f} ms. P95 de esta muestra: {p95:.1f} ms.")
    if any(estado != 200 for estado in estados):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
