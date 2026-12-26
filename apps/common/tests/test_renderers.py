"""UnifiedJSONRenderer：成功响应包成统一信封，失败响应原样输出。不访问数据库。"""

import json

from django.test import SimpleTestCase
from rest_framework.response import Response

from apps.common.renderers import UnifiedJSONRenderer
from apps.common.responses import OkResponse, failure, success


def _render(response):
    """按 DRF 渲染阶段的方式调用渲染器，返回解析后的 JSON"""
    content = UnifiedJSONRenderer().render(
        response.data, "application/json", {"response": response}
    )
    return json.loads(content.decode("utf-8"))


class UnifiedJSONRendererSuccessTest(SimpleTestCase):
    def test_普通响应被包成成功信封(self):
        response = Response({"id": 1})
        self.assertEqual(
            _render(response), success({"id": 1}), "非异常响应应被包成 {code, message, data}"
        )

    def test_OkResponse的自定义message进入信封(self):
        response = OkResponse(message="删除成功")
        self.assertEqual(
            _render(response), success(None, message="删除成功"), "OkResponse 的 message 应进信封"
        )

    def test_data为None时信封data为null(self):
        response = OkResponse()
        self.assertEqual(
            _render(response), {"code": 0, "message": "成功", "data": None}, "data 缺省应为 null"
        )


class UnifiedJSONRendererErrorTest(SimpleTestCase):
    def test_异常响应原样输出不再包一层(self):
        body = failure(409, "不能删除自己的账号", {"user_id": 1})
        response = Response(body, status=409)
        # DRF 的 handle_exception 在异常处理器返回后会这样标记响应
        response.exception = True
        self.assertEqual(_render(response), body, "异常处理器已生成最终信封，渲染器不应再包一层")

    def test_异常响应保留状态码(self):
        response = Response(failure(400, "参数错误"), status=400)
        response.exception = True
        self.assertEqual(response.status_code, 400, "渲染不改变状态码")


class UnifiedJSONRendererEncodingTest(SimpleTestCase):
    def test_中文原样输出不转义(self):
        response = OkResponse({"name": "张三"})
        content = UnifiedJSONRenderer().render(
            response.data, "application/json", {"response": response}
        )
        self.assertIn("张三".encode(), content, "ensure_ascii=False 时中文不应转成 \\uXXXX")
