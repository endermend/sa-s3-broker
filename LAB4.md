# Лабораторная №4. Проверка на сервере

Используйте выделенный стенд Ubuntu 26.04 LTS с cgroups v2, Python 3 и Docker Compose с поддержкой `!override` (2.24.4+). Нужны свободный порт 8000 и имена контейнеров `backend`, `database`, `redis`. Убедитесь, что Docker разрешает отрицательный oom_score_adj для PostgreSQL.

Запускайте из корня проекта без экспортированных переменных DB__* и REDIS__*. Стенд использует отдельный проект Compose `broker-lab`, тестовые значения из `lab.defaults` и заглушки S3. Порт опубликован на loopback. Не проксируйте его наружу. Запросы /chaos намеренно нарушают работу воркеров.

```bash
bash scripts/calibrate.sh
curl -fsS http://127.0.0.1:8000/health
docker inspect -f '{{.Name}} {{.HostConfig.OomScoreAdj}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}' backend database
python3 -u scripts/verify_lab.py | tee lab4-results.txt
```

Калибровка сначала ставит временный лимит 1 ГиБ. После ответов от трёх PID скрипт ждёт 10 секунд и берёт медиану пяти замеров memory.current, округлённую вверх до МиБ. Docker stats выводится для сравнения. К базе прибавляются 40 МиБ. Скрипт пересоздаёт только backend с одинаковыми лимитами памяти и памяти со swap. Перед повторной демонстрацией снова запустите калибровку для сброса счётчика.

## Что зафиксировать

1. В выводе проверки сохраните исходный /health и три PID. Во время блокировки соседние воркеры должны отвечать. В логах найдите WORKER TIMEOUT и сравните PID до и после. Gunicorn отсчитывает 10 секунд от последнего heartbeat. Точное время от запроса зависит от момента последнего сигнала и цикла проверки мастера.
2. Запрос на 15 МиБ должен завершиться через 5 секунд с HTTP 200. Для 60 МиБ ожидаются обрыв соединения, замена одного PID и рост oom_kill с 0 до 1. Скрипт сравнивает StartedAt PostgreSQL до и после. Выбор жертвы зависит от ядра и фактического расхода памяти. При отклонениях сохраните вывод и проверьте лимиты и swap.
3. Снимите показания на хосте. PID в журнале ядра относится к пространству PID хоста и может отличаться от worker_pid. Для сопоставления до запуска теста сохраните `docker top backend -eo pid,ppid,args` и поле NSpid из `/proc/<PID-хоста>/status`.

```bash
docker logs backend 2>&1 | grep -E 'WORKER TIMEOUT|Booting worker|SIGKILL'
sudo dmesg -T | grep -Ei 'out of memory|killed process' | tail -10
sudo ss -ltnp 'sport = :8000'
docker ps --filter publish=8000
free -h
```

В строке Killed process выпишите PID и anon-rss в КиБ. При публикации через Docker порт может обслуживать docker-proxy или правило NAT. Команда free показывает свободную память в free, буферы и кэш в buff/cache и оценку памяти, доступной новым приложениям без подкачки, в available.

## Остановка без удаления томов

```bash
LAB_MEMORY_LIMIT=1g docker compose -p broker-lab --env-file lab.defaults -f docker-compose.yaml -f compose.lab.yaml down
```
