#!/bin/sh
# Generate env.js from env.template.js using runtime environment.
# Runs automatically via the nginx image entrypoint before the server starts.
set -e

: "${API_BASE_URL:=http://localhost:8004}"
export API_BASE_URL

envsubst '${API_BASE_URL}' \
    < /usr/share/nginx/html/env.template.js \
    > /usr/share/nginx/html/env.js

echo "[rp-env] API_BASE_URL=${API_BASE_URL}"
