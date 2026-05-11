#!/usr/bin/env bash
# Canary traffic management script
# Usage:
#   ./switch_traffic.sh status       — current split
#   ./switch_traffic.sh canary-10    — 90% stable / 10% canary
#   ./switch_traffic.sh canary-50    — 50% stable / 50% canary
#   ./switch_traffic.sh promote      — 100% canary (promotion complete)
#   ./switch_traffic.sh rollback     — 100% stable (rollback)

set -euo pipefail

NGINX_CONTAINER="nginx-lb"
NGINX_DIR="./nginx"

reload_nginx() {
    docker cp "${NGINX_DIR}/$1" "${NGINX_CONTAINER}:/etc/nginx/nginx.conf"
    docker exec "${NGINX_CONTAINER}" nginx -t
    docker exec "${NGINX_CONTAINER}" nginx -s reload
    echo "Nginx перезагружен с конфигурацией: $1"
}

check_health() {
    echo "=== Проверка /health ==="
    echo "Stable (прямой доступ, порт 8001):"
    docker exec ml-service-stable python -c \
        "import urllib.request, json; r=urllib.request.urlopen('http://localhost:5000/health'); print(json.loads(r.read()))" 2>/dev/null || \
        echo "  (stable недоступен напрямую — используйте docker-compose.blue.yml)"

    echo "Canary (прямой доступ, порт 8002):"
    docker exec ml-service-canary python -c \
        "import urllib.request, json; r=urllib.request.urlopen('http://localhost:5000/health'); print(json.loads(r.read()))" 2>/dev/null || \
        echo "  (canary недоступен напрямую — используйте docker-compose.green.yml)"

    echo "Через балансировщик (порт 80) — 10 запросов:"
    for i in $(seq 1 10); do
        curl -s http://localhost/health | python3 -c "import sys, json; d=json.load(sys.stdin); print(f'  [{i}] version={d[\"version\"]}')" 2>/dev/null || \
            echo "  [$i] nginx недоступен"
    done
}

case "${1:-status}" in
    status)
        echo "=== Текущая конфигурация Nginx ==="
        docker exec "${NGINX_CONTAINER}" cat /etc/nginx/nginx.conf | grep -A5 "upstream" || echo "Nginx не запущен"
        ;;
    canary-10)
        reload_nginx "nginx.conf"
        echo "Трафик: 90% stable (v1.0.0) / 10% canary (v1.1.0)"
        check_health
        ;;
    canary-50)
        reload_nginx "nginx-50-50.conf"
        echo "Трафик: 50% stable (v1.0.0) / 50% canary (v1.1.0)"
        check_health
        ;;
    promote)
        reload_nginx "nginx-rollback.conf"
        # Swap: теперь canary становится stable
        sed -i.bak 's/server app-stable:5000;/server app-canary:5000;/' nginx/nginx-rollback.conf
        reload_nginx "nginx-rollback.conf"
        mv nginx/nginx-rollback.conf.bak nginx/nginx-rollback.conf
        echo "Promotion завершён: 100% трафика на v1.1.0"
        check_health
        ;;
    rollback)
        reload_nginx "nginx-rollback.conf"
        echo "ROLLBACK: 100% трафика возвращён на stable (v1.0.0)"
        check_health
        ;;
    *)
        echo "Использование: $0 {status|canary-10|canary-50|promote|rollback}"
        exit 1
        ;;
esac
