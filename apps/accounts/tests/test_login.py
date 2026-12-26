"""F-02 登录：POST /api/v1/auth/login，用用户名或学号加密码。"""

from rest_framework.test import APITestCase

from apps.accounts.models import Role, User
from apps.accounts.tests.helpers import (
    ATHLETE_DEFAULT,
    DEFAULT_PASSWORD,
    LOGIN_URL,
    ME_URL,
    EnvelopeAssertions,
    make_athlete,
    make_user,
)


def login(username, password):
    return {"username": username, "password": password}


class LoginSuccessTest(APITestCase, EnvelopeAssertions):
    @classmethod
    def setUpTestData(cls):
        cls.athlete = make_athlete(
            "athlete01", real_name="张三", student_no="20230001", phone="13812345678"
        )

    def test_用户名登录返回200与token(self):
        response = self.client.post(LOGIN_URL, login("athlete01", DEFAULT_PASSWORD))
        data = self.assertSuccess(response)
        self.assertTrue(data["token"], "登录成功应返回 Token")

    def test_登录响应含用户信息与角色且不含密码(self):
        response = self.client.post(LOGIN_URL, login("athlete01", DEFAULT_PASSWORD))
        user = self.assertSuccess(response)["user"]
        self.assertEqual(user["username"], "athlete01")
        self.assertEqual(user["real_name"], "张三")
        self.assertEqual(user["role"], "athlete")
        self.assertEqual(user["role_name"], "运动员")
        self.assertNotIn("password", user, "登录响应里不应出现密码字段")

    def test_登录响应含用户的权限码(self):
        response = self.client.post(LOGIN_URL, login("athlete01", DEFAULT_PASSWORD))
        user = self.assertSuccess(response)["user"]
        self.assertEqual(user["permissions"], ATHLETE_DEFAULT, "前端据权限码决定菜单与页面是否可见")

    def test_学号登录返回token(self):
        response = self.client.post(LOGIN_URL, login("20230001", DEFAULT_PASSWORD))
        data = self.assertSuccess(response)
        self.assertEqual(data["user"]["username"], "athlete01", "学号登录应识别为该学号的用户")

    def test_学号与另一用户的用户名相同时按用户名匹配(self):
        make_user("20230001", Role.Codes.JUDGE, password="Judge123!")
        response = self.client.post(LOGIN_URL, login("20230001", "Judge123!"))
        data = self.assertSuccess(response)
        self.assertEqual(data["user"]["role"], "judge", "用户名是唯一的登录名，应优先按它匹配")

    def test_登录签发的token可以访问当前用户接口(self):
        token = self.assertSuccess(
            self.client.post(LOGIN_URL, login("athlete01", DEFAULT_PASSWORD))
        )["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        data = self.assertSuccess(self.client.get(ME_URL))
        self.assertEqual(data["username"], "athlete01", "登录签发的 Token 应能通过认证")


class LoginFailureTest(APITestCase, EnvelopeAssertions):
    @classmethod
    def setUpTestData(cls):
        make_athlete("athlete01", student_no="20230001")
        make_athlete("athlete09", student_no="20230009", status=User.Status.DISABLED)

    def test_密码错误返回401(self):
        response = self.client.post(LOGIN_URL, login("athlete01", "Wrong123!"))
        self.assertEnvelope(response, 401, message="用户名或密码错误")

    def test_账号不存在返回401(self):
        response = self.client.post(LOGIN_URL, login("nobody", DEFAULT_PASSWORD))
        self.assertEnvelope(response, 401, message="用户名或密码错误")

    def test_账号被禁用返回401(self):
        response = self.client.post(LOGIN_URL, login("athlete09", DEFAULT_PASSWORD))
        self.assertEnvelope(response, 401, message="账号已被禁用，请联系管理员")

    def test_缺少用户名或密码时400(self):
        for payload in ({"password": DEFAULT_PASSWORD}, {"username": "athlete01"}):
            with self.subTest(payload=payload):
                response = self.client.post(LOGIN_URL, payload)
                self.assertEnvelope(response, 400)


class LoginIsPublicTest(APITestCase, EnvelopeAssertions):
    @classmethod
    def setUpTestData(cls):
        make_athlete("athlete01", student_no="20230001")

    def test_带无效Token请求登录不返回401(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not.a.jwt")
        response = self.client.post(LOGIN_URL, login("athlete01", DEFAULT_PASSWORD))
        self.assertSuccess(response)
