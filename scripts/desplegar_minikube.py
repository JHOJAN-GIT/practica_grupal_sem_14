#!/usr/bin/env python3
"""Construye y despliega Estante en un perfil local dedicado de Minikube."""
import argparse
import shutil
import subprocess
import sys
import time

from configuracion import RAIZ


def ejecutar(*comando, capturar=False):
    print("\n$ " + " ".join(comando), flush=True)
    return subprocess.run(comando, cwd=RAIZ, check=True, text=True, capture_output=capturar)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--perfil", default="estante", help="Perfil Minikube dedicado (por defecto estante).")
    parser.add_argument("--sin-iniciar", action="store_true", help="Usar un perfil ya iniciado.")
    parser.add_argument("--con-politicas", action="store_true", help="Instala Calico al crear el perfil y aplica NetworkPolicies.")
    args = parser.parse_args()
    for programa in ["docker", "kubectl", "minikube"]:
        if not shutil.which(programa):
            raise SystemExit(f"Falta {programa}. Instálalo y vuelve a ejecutar el comando.")
    ejecutar(sys.executable, "scripts/preparar_entorno.py")
    ejecutar("docker", "info", "--format", "{{.ServerVersion}}")
    if not args.sin_iniciar:
        inicio = ["minikube", "-p", args.perfil, "start", "--driver=docker", "--cpus=4", "--memory=6144"]
        if args.con_politicas:
            inicio.append("--cni=calico")
        ejecutar(*inicio)
    ejecutar("minikube", "-p", args.perfil, "status")
    ejecutar("minikube", "-p", args.perfil, "addons", "enable", "ingress")
    kube = ["kubectl", "--context", args.perfil]
    for carpeta, imagen in [("auth-service", "estante-auth:1.0"), ("catalog-service", "estante-catalogo:1.0"), ("frontend", "estante-interfaz:1.0")]:
        ejecutar("docker", "build", "--tag", imagen, carpeta)
        ejecutar("minikube", "-p", args.perfil, "image", "load", imagen, "--overwrite=true")
    for archivo in ["namespace.yaml", "secret.generated.yaml", "configmaps.yaml", "postgres.yaml", "services.yaml"]:
        ejecutar(*kube, "apply", "-f", "k8s/" + archivo)
    for nombre in ["auth-db", "catalog-db"]:
        ejecutar(*kube, "-n", "estante", "rollout", "status", "deployment/" + nombre, "--timeout=240s")
    # Una migración por servicio antes de levantar réplicas; evita carreras de migrate.
    ejecutar(*kube, "-n", "estante", "delete", "job", "auth-migrate", "catalog-migrate", "--ignore-not-found=true", "--wait=true")
    ejecutar(*kube, "apply", "-f", "k8s/jobs.yaml")
    for nombre in ["auth-migrate", "catalog-migrate"]:
        ejecutar(*kube, "-n", "estante", "wait", "--for=condition=complete", "job/" + nombre, "--timeout=240s")
    for archivo in ["deployment-auth.yaml", "deployment-catalog.yaml", "deployment-frontend.yaml", "disponibilidad.yaml"]:
        ejecutar(*kube, "apply", "-f", "k8s/" + archivo)
    # Los nombres de imagen son estables para el laboratorio. Forzar recreación
    # permite volver a desplegar código reconstruido con la misma etiqueta.
    ejecutar(*kube, "-n", "estante", "rollout", "restart", "deployment/auth-deploy", "deployment/catalog-deploy", "deployment/frontend-deploy")
    for nombre in ["auth-deploy", "catalog-deploy", "frontend-deploy"]:
        ejecutar(*kube, "-n", "estante", "rollout", "status", "deployment/" + nombre, "--timeout=240s")
    ejecutar(*kube, "-n", "ingress-nginx", "rollout", "status", "deployment/ingress-nginx-controller", "--timeout=300s")
    for intento in range(5):
        try:
            ejecutar(*kube, "apply", "-f", "k8s/ingress.yaml")
            break
        except subprocess.CalledProcessError:
            if intento == 4:
                raise
            time.sleep(3)
    if args.con_politicas:
        ejecutar(*kube, "apply", "-f", "k8s/politicas/network-policy.yaml")
    ejecutar(*kube, "-n", "estante", "get", "pods,svc,ingress")
    print("\nDespliegue terminado en el contexto", args.perfil)
    print("Acceso independiente del sistema operativo:")
    print(f"  kubectl --context {args.perfil} -n estante port-forward svc/frontend 8080:8080")
    print("  Abre http://localhost:8080 y deja esa terminal abierta.")
    print("Para probar el Ingress con Host estante.local, consulta README.md.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"Falló un comando (código {error.returncode}). Revisa su salida antes de continuar.")
