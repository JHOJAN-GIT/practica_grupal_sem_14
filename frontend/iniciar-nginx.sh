#!/bin/sh
set -eu
# Funciona en Docker y Kubernetes sin fijar la IP del DNS del clúster.
NGINX_RESOLVER="$(awk '/^nameserver / {print $2; exit}' /etc/resolv.conf)"
AUTH_UPSTREAM="${AUTH_UPSTREAM:-auth-service:8000}"
CATALOG_UPSTREAM="${CATALOG_UPSTREAM:-catalog-service:8000}"
export NGINX_RESOLVER AUTH_UPSTREAM CATALOG_UPSTREAM
envsubst '${NGINX_RESOLVER} ${AUTH_UPSTREAM} ${CATALOG_UPSTREAM}' < /opt/estante/nginx.conf.template > /tmp/estante-nginx.conf
exec nginx -c /tmp/estante-nginx.conf -g 'daemon off;'
