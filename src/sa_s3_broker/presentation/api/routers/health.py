import asyncio
import os
import signal
import time
from pathlib import Path
from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()
chaos_router = APIRouter(prefix="/chaos")


def _read(path: str) -> str:
    return Path(path).read_text().strip()


@router.get("/health")
@inject
async def health(session: FromDishka[AsyncSession]) -> dict[str, int | float | None]:
    try:
        async with asyncio.timeout(3):
            await session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    try:
        return metrics()
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=503, detail="Kernel metrics unavailable"
        ) from exc


def metrics() -> dict[str, int | float | None]:
    maximum = _read("/sys/fs/cgroup/memory.max")
    events = dict(
        line.split() for line in _read("/sys/fs/cgroup/memory.events").splitlines()
    )
    return {
        "worker_pid": os.getpid(),
        "oom_score_adj": int(_read("/proc/self/oom_score_adj")),
        "cgroup_memory_current_mb": int(_read("/sys/fs/cgroup/memory.current"))
        / 1048576,
        "cgroup_memory_max_mb": None if maximum == "max" else int(maximum) / 1048576,
        "cgroup_oom_kill_count": int(events["oom_kill"]),
    }


@chaos_router.post("/deadlock")
async def deadlock() -> None:
    # Gunicorn sends SIGABRT before escalating to SIGKILL.
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGABRT})
    try:
        time.sleep(20)  # noqa: ASYNC251 - deliberately stop worker heartbeats
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


@chaos_router.post("/oom")
async def oom(size_mb: Annotated[int, Query(ge=1, le=60)] = 60) -> None:
    payload = bytearray(b"x") * (size_mb * 1024 * 1024)
    await asyncio.sleep(5)
    del payload
