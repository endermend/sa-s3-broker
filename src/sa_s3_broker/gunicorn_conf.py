workers = 3
worker_class = "uvicorn.workers.UvicornWorker"

control_socket_disable = True

timeout = 10
graceful_timeout = 30

max_requests = 1000  # n
max_requests_jitter = 200  # m

bind = "0.0.0.0:8000"
