"""异常处理器 exception_handler（apps.common.handlers），不访问数据库。

视图对象用 SimpleNamespace（没有序列化器）或一个声明了 RegisterSerializer 的 GenericAPIView 代替，
只为验证处理器如何把 detail 转成 {code, message, data}；经 HTTP 的表现见 test_error_responses.py。
"""

from types import SimpleNamespace

from django.http import Http404
from django.test import SimpleTestCase
from rest_framework import exceptions
from rest_framework.generics import GenericAPIView
from rest_framework.request import Request
from rest_framework.settings import api_settings
from rest_framework.test import APIRequestFactory
from rest_framework_simplejwt.exceptions import InvalidToken

from apps.accounts.serializers import RegisterSerializer
from apps.common.exceptions import BusinessError
from apps.common.handlers import exception_handler
from apps.common.responses import failure

LOGGER_NAME = "apps.common.handlers"


def _handle(exc, view=None):
    """以 DRF 调用异常处理器的方式调用；view 缺省为一个没有序列化器的视图"""
    request = Request(APIRequestFactory().get("/api/v1/x"))
    context = {"request": request, "view": view if view is not None else SimpleNamespace()}
    return exception_handler(exc, context)


def _labeled_view():
    """一个带字段中文名的视图，用于验证「学号：…」式的提示"""

    class _RegisterLikeView(GenericAPIView):
        serializer_class = RegisterSerializer

    view = _RegisterLikeView()
    # DRF 在 initialize_request / initial 里会设这两个属性，这里手动补上
    view.request = Request(APIRequestFactory().get("/"))
    view.format_kwarg = None
    return view


class BusinessErrorHandlingTest(SimpleTestCase):
    def test_BusinessError的body原样成为响应体且状态码409(self):
        error = BusinessError("不能删除自己的账号", {"user_id": 7})
        response = _handle(error)
        self.assertEqual(response.status_code, 409, "BusinessError 应是 HTTP 409")
        self.assertEqual(response.data, error.body, "BusinessError 的 body 应原样输出")

    def test_BusinessError自定义状态码生效(self):
        response = _handle(BusinessError("被占用", status_code=400))
        self.assertEqual(response.status_code, 400, "显式传入的状态码应成为 HTTP 状态码")


class FieldErrorMessageTest(SimpleTestCase):
    """字段校验错误：data 按字段组织，message 带字段的中文名"""

    def test_字段错误的data按字段组织且message带字段中文名(self):
        exc = exceptions.ValidationError({"student_no": ["学号须为 4–20 位字母或数字"]})
        response = _handle(exc, _labeled_view())
        self.assertEqual(response.status_code, 400, "校验失败应是 HTTP 400")
        self.assertEqual(
            response.data,
            {
                "code": 400,
                "message": "学号：学号须为 4–20 位字母或数字",
                "data": {"student_no": ["学号须为 4–20 位字母或数字"]},
            },
            "message 应写成「字段中文名：错误」，data 按字段给出",
        )

    def test_多个字段的错误用分号连接(self):
        exc = exceptions.ValidationError(
            {
                "student_no": ["学号须为 4–20 位字母或数字"],
                "phone": ["请输入正确的手机号或固定电话"],
            }
        )
        response = _handle(exc, _labeled_view())
        self.assertEqual(
            response.data["message"],
            "学号：学号须为 4–20 位字母或数字；联系电话：请输入正确的手机号或固定电话",
            "多个字段的提示应用分号连接",
        )

    def test_同一字段的多条错误逐条加前缀(self):
        exc = exceptions.ValidationError({"student_no": ["错误一", "错误二"]})
        response = _handle(exc, _labeled_view())
        self.assertEqual(
            response.data["message"], "学号：错误一；学号：错误二", "每条错误都应带字段名"
        )
        self.assertEqual(
            response.data["data"], {"student_no": ["错误一", "错误二"]}, "data 保留全部错误"
        )

    def test_视图没有序列化器时不加前缀但data仍按字段(self):
        exc = exceptions.ValidationError({"student_no": ["学号须为 4–20 位字母或数字"]})
        response = _handle(exc, SimpleNamespace())
        self.assertEqual(
            response.data["message"], "学号须为 4–20 位字母或数字", "取不到字段中文名时只给错误本身"
        )
        self.assertEqual(response.data["data"], {"student_no": ["学号须为 4–20 位字母或数字"]})

    def test_非字段错误与detail不加前缀(self):
        for key in (api_settings.NON_FIELD_ERRORS_KEY, "detail"):
            with self.subTest(key=key):
                exc = exceptions.ValidationError({key: ["两次输入的密码不一致"]})
                response = _handle(exc, _labeled_view())
                self.assertEqual(
                    response.data["message"],
                    "两次输入的密码不一致",
                    f"{key} 不属于某个字段，不应加前缀",
                )


class SimpleDetailMessageTest(SimpleTestCase):
    """detail 是字符串或列表：message 直接给出，data 为空"""

    def test_字符串detail直接作为message(self):
        response = _handle(exceptions.PermissionDenied("无权限访问"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.data, failure(403, "无权限访问"), "字符串 detail 应直接成为 message"
        )

    def test_方法不允许时405且code为405(self):
        response = _handle(exceptions.MethodNotAllowed("DELETE"))
        self.assertEqual(response.status_code, 405, "不支持的 HTTP 方法应是 405")
        self.assertEqual(response.data["code"], 405, "响应体 code 应与 HTTP 状态码一致")

    def test_未登录的英文提示换成请先登录(self):
        response = _handle(exceptions.NotAuthenticated())
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data["message"], "请先登录", "code 为 not_authenticated 时应用中文提示"
        )

    def test_请求体非法的英文提示换成中文(self):
        response = _handle(exceptions.ParseError("JSON parse error - Expecting value"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["message"], "请求体不是合法的 JSON", "code 为 parse_error 时应用中文提示"
        )

    def test_对象不存在的英文提示换成中文(self):
        response = _handle(exceptions.NotFound("No User matches the given query."))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.data["message"], "访问的对象不存在", "code 为 not_found 时应用中文提示"
        )

    def test_Django的Http404也转成404信封(self):
        response = _handle(Http404("No User matches the given query."))
        self.assertEqual(response.status_code, 404, "Django 的 Http404 应按 DRF 的 NotFound 处理")
        self.assertEqual(response.data["message"], "访问的对象不存在")

    def test_Token无效的英文提示换成中文(self):
        response = _handle(InvalidToken("Token contained no recognizable user identification"))
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.data["message"],
            "登录已失效，请重新登录",
            "code 为 token_not_valid 时应用中文提示",
        )


class ErrorResponseHeadersTest(SimpleTestCase):
    def test_401响应保留WWW_Authenticate头(self):
        exc = exceptions.NotAuthenticated()
        exc.auth_header = 'Bearer realm="api"'
        response = _handle(exc)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.headers["WWW-Authenticate"], 'Bearer realm="api"', "认证头应透传给客户端"
        )


class UnhandledExceptionTest(SimpleTestCase):
    def test_未处理的异常返回500信封并记录日志(self):
        with self.assertLogs(LOGGER_NAME, level="ERROR"):
            response = _handle(RuntimeError("boom"))
        self.assertEqual(response.status_code, 500, "非 APIException 应转成 500")
        self.assertEqual(response.data, failure(500, "服务器错误"), "500 不应向客户端暴露异常内容")
