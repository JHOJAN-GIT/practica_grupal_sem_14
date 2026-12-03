FROM nginxinc/nginx-unprivileged:1.28-alpine
USER root
COPY nginx.conf /opt/estante/nginx.conf.template
COPY iniciar-nginx.sh /opt/estante/iniciar-nginx.sh
COPY index.html /usr/share/nginx/html/index.html
COPY assets/ /usr/share/nginx/html/assets/
RUN chmod 755 /opt/estante/iniciar-nginx.sh
USER 101:101
EXPOSE 8080
STOPSIGNAL SIGQUIT
ENTRYPOINT ["/opt/estante/iniciar-nginx.sh"]
