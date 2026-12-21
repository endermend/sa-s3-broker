import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sa_s3_broker.presentation.api.setup_routers import setup_routers


class WhoamiTests(unittest.TestCase):
    def setUp(self) -> None:
        app = FastAPI()
        setup_routers(app)
        self.client = TestClient(app, client=("192.0.2.1", 1234))

    def test_missing_headers(self) -> None:
        response = self.client.get("/whoami")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "peer_ip": "192.0.2.1",
                "x_real_ip": None,
                "x_forwarded_for": None,
            },
        )

    def test_forwarded_headers_do_not_replace_peer(self) -> None:
        response = self.client.get(
            "/whoami",
            headers={"X-Real-IP": "198.51.100.1", "X-Forwarded-For": "203.0.113.1"},
        )
        self.assertEqual(
            response.json(),
            {
                "peer_ip": "192.0.2.1",
                "x_real_ip": "198.51.100.1",
                "x_forwarded_for": "203.0.113.1",
            },
        )
