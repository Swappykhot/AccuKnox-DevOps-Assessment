#!/usr/bin/env bash

# Adapted from nyrahul/wisecow
# Improved HTTP response and connection handling

set -eo pipefail

SRVPORT="${SRVPORT:-4499}"
export PATH="/usr/games:$PATH"

prerequisites() {
    for cmd in fortune cowsay socat; do
        if ! command -v "$cmd" >/dev/null 2>&1; then
            echo "Missing dependency: $cmd" >&2
            exit 1
        fi
    done
}

handle_request() {
    local method path protocol header body status length

    read -r -t 5 method path protocol || return 1

    while IFS= read -r -t 5 header; do
        [[ "$header" == $'\r' || -z "$header" ]] && break
    done

    case "$path" in
        /)
            status="200 OK"
            body=$(fortune | cowsay)
            ;;
        /health)
            status="200 OK"
            body="Healthy"
            ;;
        /favicon.ico)
            status="204 No Content"
            body=""
            ;;
        *)
            status="404 Not Found"
            body="404 - Page Not Found"
            ;;
    esac

    length=$(printf '%s' "$body" | wc -c)

    printf 'HTTP/1.1 %s\r\n' "$status"
    printf 'Content-Type: text/plain; charset=utf-8\r\n'

    if [[ "$status" != "204 No Content" ]]; then
        printf 'Content-Length: %s\r\n' "$length"
    fi

    printf 'Connection: close\r\n'
    printf '\r\n'

    if [[ "$method" != "HEAD" ]]; then
        printf '%s' "$body"
    fi

    echo "Request: $method $path | Status: $status" >&2
}

main() {
    prerequisites

    echo "Wisecow server running on port $SRVPORT..."

    exec socat -T 10 \
        TCP-LISTEN:"$SRVPORT",reuseaddr,fork,max-children=50 \
        EXEC:"/app/wisecow.sh --handle"
}

if [[ "${1:-}" == "--handle" ]]; then
    handle_request
else
    main
fi
