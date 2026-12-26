"""测试辅助：数据工厂、Token 头与统一信封断言。

角色与权限来自迁移的种子数据（0002_seed_roles、0004_seed_permissions），
测试库里迁移已执行，这里不自己造角色和权限。
"""

from apps.accounts.models import Permission, Role, User
from apps.accounts.tokens import AccessToken

# 符合密码策略：至少 8 位，含字母和数字，不含空白
DEFAULT_PASSWORD = "Passw0rd!"

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"
LOGOUT_URL = "/api/v1/auth/logout"
USERS_URL = "/api/v1/users"
ROLES_URL = "/api/v1/roles"
PERMISSIONS_URL = "/api/v1/permissions"

# 种子数据里的权限清单（顺序即 sort_order）与各角色的默认权限
ALL_CODES = list(Permission.Codes.values)
JUDGE_DEFAULT = ["result.enter"]
ATHLETE_DEFAULT = ["registration.submit", "schedule.query_mine", "result.query_mine"]


def make_user(
    username,
    role_code,
    *,
    real_name=None,
    student_no=None,
    unit=None,
    phone=None,
    password=DEFAULT_PASSWORD,
    status=User.Status.ENABLED,
):
    """按角色编码造一个用户；学号、单位、电话缺省为空，状态缺省启用"""
    user = User(
        username=username,
        role=Role.objects.get(code=role_code),
        real_name=real_name or f"测试{username}",
        student_no=student_no,
        unit=unit,
        phone=phone,
        status=status,
    )
    user.set_password(password)
    user.save()
    return user


def make_admin(username="admin", **kwargs):
    return make_user(username, Role.Codes.ADMIN, **kwargs)


def make_judge(username, **kwargs):
    return make_user(username, Role.Codes.JUDGE, **kwargs)


def make_athlete(username, **kwargs):
    return make_user(username, Role.Codes.ATHLETE, **kwargs)


def bearer(user):
    """用项目的令牌类签发 Token，返回 Authorization 头的值"""
    return f"Bearer {AccessToken.for_user(user)}"


def register_payload(**overrides):
    """一份合法的注册请求体，按需覆盖字段"""
    payload = {
        "username": "athlete01",
        "password": DEFAULT_PASSWORD,
        "confirm_password": DEFAULT_PASSWORD,
        "real_name": "张三",
        "student_no": "20230001",
        "unit": "体育学院",
        "phone": "13812345678",
    }
    payload.update(overrides)
    return payload


def detail_url(user):
    return f"{USERS_URL}/{user.pk}"


def role_permissions_url(code):
    return f"{ROLES_URL}/{code}/permissions"


def held_codes(role):
    """角色在角色权限表里实际持有的权限码"""
    return set(role.permissions.values_list("code", flat=True))


def status_url(user):
    return f"{USERS_URL}/{user.pk}/status"


class EnvelopeAssertions:
    """断言统一响应信封；混入 TestCase 使用，自身不含测试"""

    def assertEnvelope(self, response, status, message=None):
        """HTTP 状态码与响应体 code 一致；给出 message 时也必须相等。返回响应体"""
        body = response.json()
        self.assertEqual(
            response.status_code, status, f"HTTP 状态码应为 {status}，实际响应：{body}"
        )
        self.assertEqual(body["code"], status, f"响应体 code 应为 {status}，实际响应：{body}")
        if message is not None:
            self.assertEqual(
                body["message"], message, f"message 应为「{message}」，实际响应：{body}"
            )
        return body

    def assertFieldError(self, response, field):
        """400 且 data 按字段给出；返回响应体"""
        body = self.assertEnvelope(response, 400)
        self.assertIn(field, body["data"], f"400 的 data 应按字段给出，缺少 {field}：{body}")
        self.assertTrue(body["data"][field], f"data.{field} 应是非空的错误列表：{body}")
        return body

    def assertSuccess(self, response, status=200, message="成功"):
        """成功信封：HTTP 状态码为 status（200 或 201），code 为 0；返回 data"""
        body = response.json()
        self.assertEqual(
            response.status_code, status, f"HTTP 状态码应为 {status}，实际响应：{body}"
        )
        self.assertEqual(body["code"], 0, f"成功响应的 code 应为 0，实际响应：{body}")
        if message is not None:
            self.assertEqual(
                body["message"], message, f"message 应为「{message}」，实际响应：{body}"
            )
        self.assertIn("data", body)
        return body["data"]

    def assertBusinessError(self, response, message, user):
        """业务冲突的信封：409，data 给出涉及的 user_id 与原因（产品方案 6.1 节）"""
        body = self.assertEnvelope(response, 409, message=message)
        self.assertEqual(body["data"]["user_id"], user.pk, "409 的 data 应给出涉及的 user_id")
        self.assertIn("reason", body["data"], "409 的 data 应含 reason，供前端直接展示")
        return body
