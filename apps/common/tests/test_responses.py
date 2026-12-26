"""统一响应体的构造（apps.common.responses），不访问数据库。"""

from django.test import SimpleTestCase

from apps.common.responses import SUCCESS, OkResponse, failure, success


class SuccessTest(SimpleTestCase):
    """success()：成功信封"""

    def test_默认信封为code_0_message成功_data为空(self):
        body = success()
        self.assertEqual(
            body,
            {"code": 0, "message": "成功", "data": None},
            "默认成功信封应为 code 0、message 成功、data 空",
        )

    def test_传入data与message时原样放入(self):
        body = success({"id": 1}, message="已退出登录")
        self.assertEqual(body["data"], {"id": 1}, "data 应原样放入信封")
        self.assertEqual(body["message"], "已退出登录", "自定义 message 应原样放入信封")

    def test_成功码常量为0(self):
        self.assertEqual(SUCCESS, 0, "成功码应与产品方案 6.1 节一致，为 0")


class FailureTest(SimpleTestCase):
    """failure()：失败信封"""

    def test_默认data为空(self):
        body = failure(404, "访问的对象不存在")
        self.assertEqual(
            body,
            {"code": 404, "message": "访问的对象不存在", "data": None},
            "失败信封应含 code、message、data",
        )

    def test_data可携带按字段组织的错误(self):
        data = {"username": ["该用户名已被使用"]}
        body = failure(400, "参数错误", data)
        self.assertIs(body["data"], data, "data 应原样放入信封，供前端按字段提示")


class OkResponseTest(SimpleTestCase):
    """OkResponse：成功响应，渲染时再由 UnifiedJSONRenderer 包信封"""

    def test_默认状态200且message为成功(self):
        response = OkResponse({"id": 1})
        self.assertEqual(response.status_code, 200, "OkResponse 默认应为 200")
        self.assertEqual(response.message, "成功", "默认 message 应为成功")
        self.assertEqual(response.data, {"id": 1}, "响应体此时还是原始数据，不应提前包信封")

    def test_可指定状态码与message(self):
        response = OkResponse(message="已退出登录", status=201)
        self.assertEqual(response.status_code, 201, "状态码应按参数")
        self.assertEqual(response.message, "已退出登录", "message 应按参数")
