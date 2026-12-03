"""Lectura mínima del .env generado. Sin dependencias externas."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def leer_entorno():
    ruta = RAIZ / ".env"
    if not ruta.exists():
        raise SystemExit("Falta .env. Ejecuta primero: python scripts/preparar_entorno.py")
    valores = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        if "=" not in linea:
            raise SystemExit("Línea inválida en .env; usa CLAVE=valor.")
        clave, valor = linea.split("=", 1)
        valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores
