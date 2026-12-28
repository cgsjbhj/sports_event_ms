"""健康检查：GET /api/v1/health、GET /api/v1/health/ready。公开接口，给容器编排的探针用。"""

from unittest.mock import patch

from django.db import DatabaseError, connection
from rest_framework.test import APITestCase

from apps.accounts.tests.helpers import EnvelopeAssertions

HEALTH_URL = "/api/v1/health"
READY_URL = "/api/v1/health/ready"


class HealthTest(APITestCase, EnvelopeAssertions):
    """不登录调用"""

    def test_存活检查应答成功(self):
        data = self.assertSuccess(self.client.get(HEALTH_URL))
        self.assertEqual(data, {"status": "ok"})

    def test_存活检查不查数据库(self):
        with patch.object(connection, "cursor", side_effect=AssertionError("存活检查不应查数据库")):
            data = self.assertSuccess(self.client.get(HEALTH_URL))
        self.assertEqual(data, {"status": "ok"})

    def test_数据库正常时就绪(self):
        data = self.assertSuccess(self.client.get(READY_URL))
        self.assertEqual(data, {"status": "ok"})

    def test_数据库连不上时返回503(self):
        with patch.object(
            connection, "cursor", side_effect=DatabaseError("Can't connect to MySQL server")
        ):
            body = self.assertEnvelope(self.client.get(READY_URL), 503, message="数据库暂时不可用")
        self.assertIsNone(body["data"])

    def test_数据库恢复后重新就绪(self):
        with patch.object(connection, "cursor", side_effect=DatabaseError("Can't connect")):
            self.assertEnvelope(self.client.get(READY_URL), 503)
        data = self.assertSuccess(self.client.get(READY_URL))
        self.assertEqual(data, {"status": "ok"})

    def test_只接受GET与HEAD(self):
        for url in (HEALTH_URL, READY_URL):
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 405)
                # HEAD 与 GET 一样应答 200，只是不带响应体
                response = self.client.head(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content, b"")

    def test_路径带末尾斜杠时返回404(self):
        self.assertEnvelope(self.client.get(f"{HEALTH_URL}/"), 404)
