#!/bin/sh
set -e

envsubst '${NGINX_IP_RULES}' < /etc/nginx/nginx.conf.template > /etc/nginx/nginx.conf

# Behind a tunnel or proxy (e.g. cloudflared) nginx sees the proxy's address, not the client's.
# NGINX_TRUSTED_PROXIES lists the proxy addresses whose NGINX_REAL_IP_HEADER is believed;
# requests from anywhere else keep their own address, so the header cannot be spoofed.
REAL_IP_CONF=/etc/nginx/real_ip.conf
: > "$REAL_IP_CONF"
if [ -n "$NGINX_TRUSTED_PROXIES" ]; then
    for cidr in $(echo "$NGINX_TRUSTED_PROXIES" | tr ',' ' '); do
        case "$cidr" in
            *[!0-9a-fA-F.:/]*)
                echo "NGINX_TRUSTED_PROXIES: invalid address '$cidr'" >&2
                exit 1
                ;;
        esac
        echo "set_real_ip_from $cidr;" >> "$REAL_IP_CONF"
    done
    header="${NGINX_REAL_IP_HEADER:-CF-Connecting-IP}"
    case "$header" in
        *[!A-Za-z0-9-]*)
            echo "NGINX_REAL_IP_HEADER: invalid header name '$header'" >&2
            exit 1
            ;;
    esac
    echo "real_ip_header $header;" >> "$REAL_IP_CONF"
fi

exec nginx -g 'daemon off;'
