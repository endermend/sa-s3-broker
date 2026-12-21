import unittest
from unittest.mock import AsyncMock, patch

from dishka import Provider, Scope, make_async_container
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from sa_s3_broker.presentation.api.routers import health
from sa_s3_broker.presentation.api.setup_routers import setup_routers


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.session = AsyncMock(spec=AsyncSession)
        provider = Provider()
        provider.provide(
            lambda: self.session, scope=Scope.REQUEST, provides=AsyncSession
        )
        app = FastAPI()
        setup_routers(app)
        setup_dishka(container=make_async_container(provider), app=app)
        self.client = TestClient(app)

    def test_database_failure(self):
        self.session.execute.side_effect = RuntimeError("unavailable")
        self.assertEqual(self.client.get("/health").status_code, 503)

    def test_metrics(self):
        with patch.object(
            health, "_read", side_effect=["max", "oom_kill 2", "0", "1048576"]
        ):
            result = self.client.get("/health").json()
        self.assertIsNone(result["cgroup_memory_max_mb"])
        self.assertEqual(result["cgroup_memory_current_mb"], 1)
        self.assertEqual(result["cgroup_oom_kill_count"], 2)
        self.assertEqual(str(self.session.execute.await_args.args[0]), "SELECT 1")


class ChaosTests(unittest.TestCase):
    def test_registration_and_bounds(self):
        with patch.dict("os.environ", {"LAB_CHAOS": "0"}):
            app = FastAPI()
            setup_routers(app)
        self.assertEqual(TestClient(app).post("/chaos/oom").status_code, 404)
        with patch.dict("os.environ", {"LAB_CHAOS": "1"}):
            app = FastAPI()
            setup_routers(app)
        client = TestClient(app)
        self.assertEqual(client.post("/chaos/oom?size_mb=0").status_code, 422)
        self.assertEqual(client.post("/chaos/oom?size_mb=61").status_code, 422)

    def test_deadlock_restores_signal_mask(self):
        import asyncio

        with (
            patch.object(health, "signal") as signals,
            patch.object(health.time, "sleep") as sleep,
        ):
            asyncio.run(health.deadlock())
        sleep.assert_called_once_with(20)
        self.assertEqual(signals.pthread_sigmask.call_count, 2)
