"""F-01 运动员注册：POST /api/v1/auth/register。"""

from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.accounts.tests.helpers import (
    DEFAULT_PASSWORD,
    LOGIN_URL,
    REGISTER_URL,
    EnvelopeAssertions,
    make_athlete,
    register_payload,
)


class RegisterSuccessTest(APITestCase, EnvelopeAssertions):
    def test_合法请求返回201与成功信封(self):
        response = self.client.post(REGISTER_URL, register_payload())
        self.assertSuccess(response, 201, message="成功")

    def test_响应data是新用户信息且不含密码(self):
        response = self.client.post(REGISTER_URL, register_payload())
        data = self.assertSuccess(response, 201)
        self.assertEqual(data["username"], "athlete01")
        self.assertEqual(data["real_name"], "张三")
        self.assertEqual(data["student_no"], "20230001")
        self.assertEqual(data["phone"], "13812345678")
        self.assertNotIn("password", data, "响应里不应出现密码字段")

    def test_新用户角色为运动员(self):
        response = self.client.post(REGISTER_URL, register_payload())
        user = User.objects.get(username="athlete01")
        self.assertEqual(user.role.code, "athlete", "注册的用户角色固定为运动员")
        self.assertEqual(response.json()["data"]["role"], "athlete", "响应里的角色编码应是 athlete")
        self.assertEqual(response.json()["data"]["role_name"], "运动员")

    def test_新用户默认为启用状态(self):
        response = self.client.post(REGISTER_URL, register_payload())
        self.assertEqual(
            response.json()["data"]["status"], User.Status.ENABLED, "新注册用户应可直接使用"
        )

    def test_密码以哈希保存且可用明文校验(self):
        self.client.post(REGISTER_URL, register_payload())
        user = User.objects.get(username="athlete01")
        self.assertNotEqual(user.password, DEFAULT_PASSWORD, "库里不应保存明文密码")
        self.assertNotIn(DEFAULT_PASSWORD, user.password, "哈希里不应包含明文")
        self.assertTrue(user.check_password(DEFAULT_PASSWORD), "保存的哈希应能通过 check_password")

    def test_注册后可用该账号登录(self):
        self.client.post(REGISTER_URL, register_payload())
        response = self.client.post(
            LOGIN_URL, {"username": "athlete01", "password": DEFAULT_PASSWORD}
        )
        self.assertSuccess(response, 200, message="成功")


class RegisterValidationTest(APITestCase, EnvelopeAssertions):
    """字段格式规则逐条：非法取值应 400、data 指向该字段，且不创建用户"""

    def assertRejected(self, field, **overrides):
        response = self.client.post(REGISTER_URL, register_payload(**overrides))
        self.assertFieldError(response, field)
        self.assertFalse(User.objects.exists(), f"{field} 非法时不应创建用户")

    def test_缺少必填项时400并指向该字段(self):
        for field in register_payload():
            payload = register_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.post(REGISTER_URL, payload), field)

    def test_用户名格式不合法时400(self):
        for value in ("abc", "a" * 21, "ab-cd", "ab.cd", "ab cd", "用户名"):
            with self.subTest(value=value):
                self.assertRejected("username", username=value)

    def test_用户名边界值可注册(self):
        for index, value in enumerate(("abcd", "a" * 20)):
            with self.subTest(value=value):
                # 学号不能重复，每一轮用不同的学号
                payload = register_payload(username=value, student_no=f"2023{index:06d}")
                response = self.client.post(REGISTER_URL, payload)
                self.assertSuccess(response, 201, message="成功")

    def test_密码不足8位时400(self):
        self.assertRejected("password", password="a1b2c3d", confirm_password="a1b2c3d")

    def test_密码不含数字时400(self):
        self.assertRejected("password", password="abcdefgh", confirm_password="abcdefgh")

    def test_密码不含字母时400(self):
        self.assertRejected("password", password="12345678", confirm_password="12345678")

    def test_密码含空白字符时400(self):
        for value in ("Pass word1", " Passw0rd!", "Passw0rd!\t"):
            with self.subTest(value=value):
                self.assertRejected("password", password=value, confirm_password=value)

    def test_密码超过64位时400(self):
        self.assertRejected("password", password="a1" * 33, confirm_password="a1" * 33)

    def test_两次密码不一致时400并指向confirm_password(self):
        self.assertRejected("confirm_password", confirm_password="Passw0rd2")

    def test_学号格式不合法时400(self):
        for value in ("123", "2023/001", "2023 0001"):
            with self.subTest(value=value):
                self.assertRejected("student_no", student_no=value)

    def test_学号边界值可注册(self):
        for index, value in enumerate(("2023", "a" * 20)):
            with self.subTest(value=value):
                payload = register_payload(username=f"athlete{index:02d}", student_no=value)
                self.assertSuccess(self.client.post(REGISTER_URL, payload), 201, message="成功")

    def test_电话格式不合法时400(self):
        for value in ("12345678901", "1381234567", "010-123456", "abc"):
            with self.subTest(value=value):
                self.assertRejected("phone", phone=value)

    def test_固话可以注册(self):
        for index, value in enumerate(("010-12345678", "0371-1234567")):
            with self.subTest(value=value):
                payload = register_payload(
                    username=f"athlete{index:02d}", student_no=f"2024{index:06d}", phone=value
                )
                self.assertSuccess(self.client.post(REGISTER_URL, payload), 201, message="成功")

    def test_姓名全是空白时400(self):
        self.assertRejected("real_name", real_name="   ")

    def test_单位全是空白时400(self):
        self.assertRejected("unit", unit="   ")


class RegisterConflictTest(APITestCase, EnvelopeAssertions):
    @classmethod
    def setUpTestData(cls):
        cls.athlete = make_athlete("athlete01", student_no="20230001")

    def test_用户名重复时400并指向username(self):
        response = self.client.post(REGISTER_URL, register_payload(student_no="20230099"))
        body = self.assertFieldError(response, "username")
        self.assertIn("该用户名已被使用", body["data"]["username"], "提示应说明用户名已被使用")

    def test_学号重复时400并指向student_no(self):
        response = self.client.post(REGISTER_URL, register_payload(username="athlete02"))
        body = self.assertFieldError(response, "student_no")
        self.assertIn("该学号已被使用", body["data"]["student_no"], "提示应说明学号已被使用")

    def test_用户名与学号同时重复时两个字段都给出(self):
        response = self.client.post(REGISTER_URL, register_payload())
        body = self.assertEnvelope(response, 400)
        self.assertIn("username", body["data"], "data 应含 username")
        self.assertIn("student_no", body["data"], "data 应含 student_no")
        self.assertEqual(User.objects.count(), 1, "被拒绝的注册不应创建用户")


class RegisterIsPublicTest(APITestCase, EnvelopeAssertions):
    def test_带无效Token请求注册不返回401(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not.a.jwt")
        response = self.client.post(REGISTER_URL, register_payload())
        self.assertSuccess(response, 201, message="成功")


class RegisterErrorMessageTest(APITestCase, EnvelopeAssertions):
    """参数错误的提示写法（产品方案 6.1 节：message 中给出具体字段）"""

    def test_参数错误的message带字段中文名(self):
        response = self.client.post(REGISTER_URL, register_payload(student_no="123"))
        body = self.assertFieldError(response, "student_no")
        self.assertIn("学号：", body["message"], "message 应写成「学号：…」，让前端可直接展示")
