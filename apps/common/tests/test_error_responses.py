"""经 HTTP 验证统一错误响应：404、405、请求体不是合法 JSON 的 400，以及兜底视图。

只打公开接口（注册），不访问数据库。需要登录态的错误响应见 apps/accounts/tests。
"""

import json

from django.test import RequestFactory, SimpleTestCase
from rest_framework.test import APISimpleTestCase

from sports_event_ms.views import page_not_found, server_error

REGISTER_URL = "/api/v1/auth/register"


class PageNotFoundTest(APISimpleTestCase):
    """没有路由匹配时由 handler404 返回信封 JSON"""

    def test_未匹配的URL返回404信封(self):
        response = self.client.get("/api/v1/no-such-path")
        self.assertEqual(response.status_code, 404, "未匹配的地址应是 404")
        self.assertEqual(
            response.json(),
            {"code": 404, "message": "访问的地址不存在", "data": None},
            "404 也应是统一信封",
        )

    def test_路径带末尾斜杠时不算匹配(self):
        response = self.client.get("/api/v1/users/")
        self.assertEqual(
            response.status_code, 404, "接口路径不带末尾斜杠（与方案 6.2 节一致），带斜杠应 404"
        )


class MethodNotAllowedTest(APISimpleTestCase):
    def test_公开接口不支持的方法返回405且code为405(self):
        response = self.client.delete(REGISTER_URL)
        self.assertEqual(response.status_code, 405, "注册只支持 POST，DELETE 应是 405")
        body = response.json()
        self.assertEqual(body["code"], 405, "响应体 code 应与 HTTP 状态码一致")

    def test_405响应的Allow头列出允许的方法(self):
        response = self.client.delete(REGISTER_URL)
        self.assertIn("POST", response["Allow"], "Allow 头应告诉客户端允许的方法")


class ParseErrorTest(APISimpleTestCase):
    def test_请求体不是合法JSON时返回400(self):
        response = self.client.post(REGISTER_URL, data="{bad json", content_type="application/json")
        self.assertEqual(response.status_code, 400, "非法 JSON 应是 400 而不是 500")
        self.assertEqual(
            response.json(),
            {"code": 400, "message": "请求体不是合法的 JSON", "data": None},
            "解析失败的提示应为中文",
        )


class FallbackViewTest(SimpleTestCase):
    """sports_event_ms.views 里的兜底视图可直接调用"""

    def test_page_not_found返回404信封(self):
        response = page_not_found(RequestFactory().get("/x"))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            json.loads(response.content), {"code": 404, "message": "访问的地址不存在", "data": None}
        )

    def test_server_error返回500信封(self):
        response = server_error(RequestFactory().get("/x"))
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            json.loads(response.content), {"code": 500, "message": "服务器错误", "data": None}
        )
