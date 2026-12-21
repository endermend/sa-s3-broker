# Лабораторная №5. Сетевой периметр

Целевая ОС по заданию — Ubuntu 26.04. Проверенный стенд vm-alpha работает под Ubuntu 24.04.5 LTS. На нём сохранён режим лабораторной №4 с лимитом 449 МиБ. Для обычного Compose маршруты chaos выключены.

## Установка на чистой ВМ

Оставьте текущий SSH-сеанс открытым и проверьте второй вход непривилегированного пользователя по ключу на TCP 22. Обеспечьте доступ к консоли ВМ. В облачной группе безопасности разрешите входящий TCP 22 со своего адреса, 80 и 443 с адресов демонстрации. Проверьте прежние правила UFW и отсутствие конфликтующих сайтов Nginx. Скрипт TLS отключает стандартный сайт Ubuntu.

```bash
sudo apt-get update
sudo apt-get install nginx fail2ban python3-systemd ufw
sudo ufw show added
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw enable
read -rp 'Публичный IPv4 ВМ: ' IP
sudo bash deploy/lab5/tls.sh "$IP"
sudo install -m644 deploy/lab5/sshd.local /etc/fail2ban/jail.d/99-broker.local
sudo fail2ban-client -t && sudo systemctl enable --now fail2ban
sudo fail2ban-client reload
sudo install -m644 deploy/lab5/00-broker.conf /etc/ssh/sshd_config.d/
sudo sshd -t && sudo sshd -T | grep -E 'permitrootlogin|passwordauthentication|authenticationmethods'
```

Ожидаются no, no и publickey соответственно. Если параметры отличаются, проверьте более ранние директивы и блоки Match. После проверки выполните `sudo systemctl reload ssh` и откройте новый сеанс по ключу до закрытия первого. Для отката нового фрагмента переместите его за пределы sshd_config.d, повторите sshd -t и reload.

Для запуска backend на новом стенде выполните калибровку из [LAB4.md](LAB4.md). Публичные запросы идут через Nginx. Не публикуйте порты БД и Redis. Для исходящего трафика оставьте штатные правила Docker.

## Демонстрация

На ВМ выполните следующие команды. В качестве IP для локальной проверки запретов используйте частный адрес интерфейса ВМ, для проверки из другой сети — публичный адрес. Флаг -k используется только для демонстрации с самоподписанным сертификатом.

```bash
sudo ufw status verbose
sudo docker ps --format '{{.Names}} {{.Ports}}'
sudo docker exec backend python -S -c 'import urllib.request; print(urllib.request.urlopen("https://pypi.org/simple/pip/",timeout=6).status)'
sudo stat -c '%U %a' /etc/nginx/broker.key
openssl x509 -in /etc/nginx/broker.crt -noout -ext subjectAltName -dates
curl --cacert /etc/nginx/broker.crt -I https://127.0.0.1/docs
sudo fail2ban-client status sshd
for p in maxretry findtime bantime; do sudo fail2ban-client get sshd "$p"; done
read -rp 'IP для проверки: ' IP
curl -I "http://$IP/whoami"
openssl s_client -connect "$IP:443" -tls1_2 -brief </dev/null
openssl s_client -connect "$IP:443" -tls1_3 -brief </dev/null
curl -ksS -H 'X-Forwarded-For: 192.0.2.1' "https://$IP/whoami"
for path in docs openapi.json chaos/deadlock; do
    curl -ksS -o /dev/null -w "%{http_code} $path\n" "https://$IP/$path"
done
seq 12 | xargs -P12 -I@ curl -ks -o /dev/null -w '%{http_code}\n' "https://$IP/whoami" | sort | uniq -c
```

Ожидаются ключ root 600, параметры Fail2ban 3/300/120, HTTP 301, отказ TLS 1.2 и успешный TLS 1.3. В whoami адрес Docker-шлюза виден как peer_ip, оба заголовка содержат адрес клиента Nginx. Для нелокального адреса ожидаются три ответа 403 и часть ответов 429 при всплеске. GET на локальный /chaos/deadlock даёт 405 без запуска сбоя.
