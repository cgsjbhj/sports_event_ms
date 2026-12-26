"""F-03 身份校验：GET /auth/me 与 Token 的有效性，退出登录的黑名单。

过期 Token 不靠改设置：AccessToken.lifetime 是类属性、在导入时固定，覆写 SIMPLE_JWT 不会生效，
所以直接把 exp 设成过去。做法依据 rest_framework_simplejwt/tokens.py 的 set_exp 与 check_exp。
"""

from datetime import timedelta

from rest_framework.test import APITestCase
from rest_framework_simplejwt.backends import TokenBackend
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.state import token_backend

from apps.accounts.models import User
from apps.accounts.tests.helpers import (
    ALL_CODES,
    JUDGE_DEFAULT,
    LOGOUT_URL,
    ME_URL,
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.accounts.tokens import AccessToken


def expired_token(user):
    """合法签发但已过期的令牌：exp = 签发时刻 - 1 分钟"""
    token = AccessToken.for_user(user)
    token.set_exp(lifetime=-timedelta(minutes=1))
    return str(token)


def forged_token(user):
    """用错误密钥签发、声称是该用户的令牌"""
    payload = AccessToken.for_user(user).payload
    return TokenBackend("HS256", "wrong-secret").encode(payload)


def tampered_token(user):
    """合法令牌，改动签名部分的第一个字符"""
    header, payload, signature = str(AccessToken.for_user(user)).split(".")
    altered = "A" if signature[0] != "A" else "B"
    return f"{header}.{payload}.{altered}{signature[1:]}"


def token_without_user_id(user):
    """用正确密钥签发，但没有用户标识的令牌"""
    payload = dict(AccessToken.for_user(user).payload)
    del payload[api_settings.USER_ID_CLAIM]
    return token_backend.encode(payload)


class MeTest(APITestCase, EnvelopeAssertions):
    @classmethod
    def setUpTestData(cls):
        cls.athlete = make_athlete(
            "athlete01", real_name="张三", student_no="20230001", phone="13812345678"
        )
        cls.judge = make_judge("judge01")
        cls.admin = make_admin("admin")

    def test_有效token返回当前用户(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        data = self.assertSuccess(self.client.get(ME_URL))
        self.assertEqual(data["username"], "athlete01")
        self.assertEqual(data["real_name"], "张三")
        self.assertEqual(data["student_no"], "20230001")
        self.assertEqual(data["phone"], "13812345678")
        self.assertEqual(data["role"], "athlete")
        self.assertEqual(data["status"], User.Status.ENABLED)
        self.assertEqual(data["status_label"], "启用")
        self.assertNotIn("password", data, "当前用户信息里不应出现密码字段")

    def test_me含当前用户的权限码_裁判默认只有成绩录入(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        data = self.assertSuccess(self.client.get(ME_URL))
        self.assertEqual(data["permissions"], JUDGE_DEFAULT)

    def test_me含当前用户的权限码_管理员有全部权限(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        data = self.assertSuccess(self.client.get(ME_URL))
        self.assertEqual(data["permissions"], ALL_CODES)

    def test_各角色都可用有效token访问(self):
        for user in (self.athlete, self.judge, self.admin):
            with self.subTest(role=user.role.code):
                self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
                self.assertSuccess(self.client.get(ME_URL))

    def test_不带token返回401(self):
        self.assertEnvelope(self.client.get(ME_URL), 401, message="请先登录")

    def test_Authorization头不是Bearer时视为未登录(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {AccessToken.for_user(self.athlete)}")
        self.assertEnvelope(self.client.get(ME_URL), 401)

    def test_伪造的token返回401(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {forged_token(self.athlete)}")
        self.assertEnvelope(self.client.get(ME_URL), 401)

    def test_篡改过的token返回401(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tampered_token(self.athlete)}")
        self.assertEnvelope(self.client.get(ME_URL), 401)

    def test_过期的token返回401(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {expired_token(self.athlete)}")
        self.assertEnvelope(self.client.get(ME_URL), 401)

    def test_缺少用户标识的token返回401(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token_without_user_id(self.athlete)}")
        self.assertEnvelope(self.client.get(ME_URL), 401)

    def test_用户被禁用后已有token立即失效(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.assertSuccess(self.client.get(ME_URL))
        User.objects.filter(pk=self.athlete.pk).update(status=User.Status.DISABLED)
        self.assertEnvelope(self.client.get(ME_URL), 401, message="账号已被禁用，请联系管理员")

    def test_账号被删除后token失效(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.athlete.delete()
        self.assertEnvelope(self.client.get(ME_URL), 401, message="账号不存在，请重新登录")


class LogoutTest(APITestCase, EnvelopeAssertions):
    @classmethod
    def setUpTestData(cls):
        cls.athlete = make_athlete("athlete01")

    def test_退出登录返回200(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.assertSuccess(self.client.post(LOGOUT_URL), 200, message="已退出登录")

    def test_退出后同一token再访问me返回401(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.client.post(LOGOUT_URL)
        self.assertEnvelope(self.client.get(ME_URL), 401)

    def test_退出只影响当前token(self):
        other = bearer(self.athlete)
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.client.post(LOGOUT_URL)
        self.client.credentials(HTTP_AUTHORIZATION=other)
        self.assertSuccess(self.client.get(ME_URL))

    def test_未登录时退出返回401(self):
        self.assertEnvelope(self.client.post(LOGOUT_URL), 401)
