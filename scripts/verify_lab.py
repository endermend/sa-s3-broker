"""Run destructive lab checks against a locally calibrated Docker deployment."""

import concurrent.futures
import json
import subprocess
import time
import urllib.error
import urllib.request

BASE = "http://localhost:8000"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def request(path, method="GET", timeout=4):
    req = urllib.request.Request(BASE + path, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.status, json.load(response)


def health():
    status, data = request("/health")
    if status != 200:
        raise RuntimeError(f"health returned {status}")
    return data


def workers():
    deadline = time.monotonic() + 15
    pids = set()
    while len(pids) < 3 and time.monotonic() < deadline:
        pids.add(health()["worker_pid"])
        time.sleep(0.1)
    return pids


def wait_workers(old):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        current = workers()
        if len(current) == 3 and len(old - current) == 1 and len(current - old) == 1:
            return current
        time.sleep(0.5)
    raise RuntimeError(f"worker replacement not observed: {old} -> {current}")


def main():
    initial = health()
    print("Before:", initial)
    limit = initial["cgroup_memory_max_mb"]
    current = initial["cgroup_memory_current_mb"]
    if limit is None or abs(limit - current - 40) > 5:
        raise RuntimeError(
            f"backend not calibrated: current={current}, max={limit}, expected +40 MiB"
        )
    before = workers()
    if len(before) != 3:
        raise RuntimeError(f"expected three workers, found {before}")
    db_started = docker("inspect", "-f", "{{.State.StartedAt}}", "database")
    print(f"Initial workers: {before}; memory: {current}/{limit} MiB", flush=True)
    since = str(int(time.time()))
    with concurrent.futures.ThreadPoolExecutor() as pool:
        deadlock = pool.submit(request, "/chaos/deadlock", "POST", 30)
        time.sleep(1)
        for _ in range(3):
            print("During:", health())
            time.sleep(1)
        try:
            deadlock.result()
        except urllib.error.HTTPError:
            raise
        except OSError:
            pass
        else:
            raise RuntimeError("deadlock request unexpectedly succeeded")
    after = wait_workers(before)
    print("After deadlock:", health())
    logs = subprocess.run(
        ["docker", "logs", "--since", since, "backend"],
        capture_output=True,
        text=True,
        check=True,
    )
    if "WORKER TIMEOUT" not in logs.stderr + logs.stdout:
        raise RuntimeError("WORKER TIMEOUT missing from backend logs")
    print(f"Deadlock replacement: {before} -> {after}", flush=True)
    status, _ = request("/chaos/oom?size_mb=15", "POST", 15)
    if status != 200:
        raise RuntimeError(f"15 MiB returned {status}")
    baseline = health()["cgroup_oom_kill_count"]
    if baseline != 0:
        raise RuntimeError(f"expected initial oom_kill count 0, got {baseline}")
    try:
        request("/chaos/oom?size_mb=60", "POST", 20)
    except urllib.error.HTTPError:
        raise
    except OSError:
        pass
    else:
        raise RuntimeError("60 MiB request unexpectedly succeeded")
    final = wait_workers(after)
    result = health()
    print("After OOM:", result)
    if result["cgroup_oom_kill_count"] != 1:
        raise RuntimeError(
            f"expected oom_kill count 1, got {result['cgroup_oom_kill_count']}"
        )
    if docker("inspect", "-f", "{{.State.StartedAt}}", "database") != db_started:
        raise RuntimeError("database restarted")
    print(f"OOM replacement: {after} -> {final}; oom_kill: 0 -> 1; database unchanged")
    print(
        "Inspect kernel journal for killed PID and anon-rss: journalctl -k --since '5 minutes ago'"
    )


if __name__ == "__main__":
    main()
