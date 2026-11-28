import multiprocessing  # noqa: F401

workers = 3
worker_class = "uvicorn.workers.UvicornWorker"

control_socket_disable = True # TODO: add control socket to tmp

timeout = 60
graceful_timeout = 30

max_requests = 1000  # n
max_requests_jitter = 200 # m

bind = "0.0.0.0:8000"
