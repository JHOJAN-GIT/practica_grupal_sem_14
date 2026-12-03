#!/usr/bin/env python3
"""Valida el flujo JWT y el manejo real de 401/429/503. Solo biblioteca estándar."""
import argparse
import json
import sys
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from configuracion import leer_entorno


def peticion(base, ruta, metodo="GET", datos=None, token=None):
    request_id = uuid.uuid4().hex
    headers = {"Content-Type": "application/json", "X-Request-ID": request_id}
    if token:
        headers["Authorization"] = "Bearer " + token
    contenido = json.dumps(datos).encode() if datos is not None else None
    solicitud = Request(base.rstrip("/") + ruta, data=contenido, headers=headers, method=metodo)
    try:
        respuesta = urlopen(solicitud, timeout=30)
    except HTTPError as error:
        respuesta = error
    except URLError as error:
        raise SystemExit("No se pudo conectar: " + str(error.reason))
    with respuesta:
        bruto = respuesta.read().decode("utf-8", errors="replace")
        try:
            cuerpo = json.loads(bruto)
        except json.JSONDecodeError:
            cuerpo = {"detalle": bruto[:500]}
        return respuesta.status, cuerpo, {k.lower(): v for k, v in respuesta.headers.items()}, request_id


def comprobar(condicion, mensaje):
    if not condicion:
        raise SystemExit("FALLO: " + mensaje)
    print("OK:", mensaje)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", "--base-url", dest="url", default="http://localhost:8080")
    parser.add_argument("--sin-429", action="store_true", help="Omitir la ráfaga controlada de logins incorrectos.")
    parser.add_argument("--esperar-503", metavar="RUTA", help="Solo verifica 503 en esta ruta; provoca antes el fallo siguiendo README.")
    parser.add_argument("--mostrar-token", action="store_true", help="Imprime JWT completo para una evidencia local; no lo publiques.")
    args = parser.parse_args()
    if args.esperar_503:
        estado, cuerpo, _, rid = peticion(args.url, args.esperar_503)
        comprobar(estado == 503, f"Servicio indisponible responde 503 (recibido {estado}).")
        print(json.dumps(cuerpo, ensure_ascii=False, indent=2))
        print("X-Request-ID enviado:", rid)
        return
    valores = leer_entorno()
    estado, _, _, _ = peticion(args.url, "/api/catalogo/productos/")
    comprobar(estado == 401, "Consulta sin token rechazada con 401.")
    estado, login, headers, request_id = peticion(args.url, "/api/auth/login/", "POST", {"correo": valores["DEMO_ADMIN_EMAIL"], "contrasena": valores["DEMO_ADMIN_PASSWORD"]})
    comprobar(estado == 200 and bool(login.get("token")), "Autenticación correcta y JWT emitido.")
    token = login["token"]
    print("Usuario:", login.get("usuario", {}).get("correo", valores["DEMO_ADMIN_EMAIL"]))
    print("JWT:", token if args.mostrar_token else token[:22] + "… [oculto]")
    comprobar(headers.get("x-request-id") == request_id, "X-Request-ID conservado.")
    estado, catalogo, _, _ = peticion(args.url, "/api/catalogo/productos/?por_pagina=3", token=token)
    comprobar(estado == 200 and isinstance(catalogo.get("resultados"), list), "Catálogo accesible con JWT válido.")
    print("Total de productos:", catalogo.get("total"))
    estado, _, _, _ = peticion(args.url, "/api/catalogo/productos/", token=token + "alterado")
    comprobar(estado == 401, "JWT alterado rechazado con 401.")
    if not args.sin_429:
        limite = int(valores.get("AUTH_LOGIN_RATE", "10"))
        # Cuenta inexistente y distinta por ejecución: no bloquea el correo administrador.
        correo_prueba = "limite-" + uuid.uuid4().hex[:10] + "@prueba.invalid"
        for _ in range(min(limite + 2, 150)):
            estado, cuerpo, headers, _ = peticion(args.url, "/api/auth/login/", "POST", {"correo": correo_prueba, "contrasena": "CredencialIncorrecta123!"})
            if estado == 429:
                break
        comprobar(estado == 429, "Límite de solicitudes devuelve 429.")
        demora = headers.get("retry-after")
        comprobar(bool(demora), "Respuesta 429 incluye Retry-After.")
        print("Tiempo de espera indicado:", demora, "segundos.")
    print("\nValidación finalizada. Para 503 usa el escenario controlado del README.")


if __name__ == "__main__":
    main()
