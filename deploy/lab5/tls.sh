#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ip=${1:?Pass the public IPv4 address}
python3 -c 'import ipaddress,sys; ipaddress.IPv4Address(sys.argv[1])' "$ip"
umask 077
if [[ ! -e /etc/nginx/broker.key && ! -e /etc/nginx/broker.crt ]]; then
    openssl req -x509 -newkey rsa:3072 -nodes -days 365 -subj "/CN=$ip" \
        -addext "subjectAltName=IP:$ip,IP:127.0.0.1" \
        -keyout /etc/nginx/broker.key -out /etc/nginx/broker.crt
fi
chmod 600 /etc/nginx/broker.key
chmod 644 /etc/nginx/broker.crt
openssl x509 -in /etc/nginx/broker.crt -noout -checkip "$ip" | grep 'does match'
sed "s/__VM_IP__/$ip/g" nginx.conf > /etc/nginx/sites-available/broker
ln -sfn /etc/nginx/sites-available/broker /etc/nginx/sites-enabled/broker
if [[ $(readlink -f /etc/nginx/sites-enabled/default) == /etc/nginx/sites-available/default ]]; then
    unlink /etc/nginx/sites-enabled/default
fi
nginx -t
systemctl enable --now nginx
systemctl reload nginx
