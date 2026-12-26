"""业务异常 BusinessError（apps.common.exceptions），不访问数据库。"""

from django.test import SimpleTestCase

from apps.common.exceptions import BusinessError


class BusinessErrorTest(SimpleTestCase):
    def test_默认HTTP状态码为409(self):
        self.assertEqual(BusinessError().status_code, 409, "违反业务规则对应 HTTP 409")

    def test_默认信封为code_409_message操作失败(self):
        self.assertEqual(
            BusinessError().body,
            {"code": 409, "message": "操作失败", "data": None},
            "默认信封应符合方案 6.1 节",
        )

    def test_传入message与data时写入信封(self):
        error = BusinessError("不能删除自己的账号", {"user_id": 7})
        self.assertEqual(
            error.body,
            {"code": 409, "message": "不能删除自己的账号", "data": {"user_id": 7}},
            "data 应给出违反的规则与原因",
        )

    def test_detail与信封message一致(self):
        error = BusinessError("不能删除自己的账号")
        self.assertEqual(
            str(error.detail), "不能删除自己的账号", "DRF 看到的 detail 应与信封 message 一致"
        )

    def test_可覆盖code与状态码(self):
        error = BusinessError("已被占用", None, code=400, status_code=400)
        self.assertEqual(error.status_code, 400, "显式传入的状态码应生效")
        self.assertEqual(error.body["code"], 400, "显式传入的 code 应生效")
