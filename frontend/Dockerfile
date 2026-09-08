# syntax=docker/dockerfile:1
FROM nginx:1.27-alpine

# envsubst (gettext) for runtime config injection
RUN apk add --no-cache gettext

# Static assets
COPY index.html paper-sections.html env.template.js /usr/share/nginx/html/
COPY css/ /usr/share/nginx/html/css/
COPY js/ /usr/share/nginx/html/js/

# Server config
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Runtime env injection: generates env.js from API_BASE_URL before nginx starts.
# The official nginx image runs executable *.sh in /docker-entrypoint.d/ at boot.
COPY 40-rp-env.sh /docker-entrypoint.d/40-rp-env.sh
RUN chmod +x /docker-entrypoint.d/40-rp-env.sh

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
