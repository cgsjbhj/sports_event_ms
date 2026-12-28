"""管理员账号只能由管理员角色管理。

权限可配置之后，裁判、运动员也可能被授予「用户账号管理」。它们可以维护普通账号，
但不能新增管理员、修改、启用禁用或删除管理员账号，也不能把任何账号设为管理员：
否则持有该权限的账号可以把自己人提升为管理员，绕开「管理员角色固定」的设定。
"""

from django.test import TestCase
from rest_framework.test import APITestCase

from apps.accounts.models import Permission, Role, User
from apps.accounts.services import AccountService
from apps.accounts.tests.helpers import (
    DEFAULT_PASSWORD,
    USERS_URL,
    EnvelopeAssertions,
    bearer,
    detail_url,
    make_admin,
    make_athlete,
    make_judge,
    status_url,
)
from apps.accounts.tests.test_user_management import account_payload, judge_payload
from apps.common.exceptions import BusinessError


def grant_user_manage(role_code):
    """给某个角色加上「用户账号管理」权限"""
    Role.objects.get(code=role_code).permissions.add(Permission.objects.get(code="user.manage"))


class AdminAccountGuardTest(APITestCase, EnvelopeAssertions):
    """以「被授予 user.manage 的裁判」身份调用接口"""

    def setUp(self):
        self.admin = make_admin("admin")
        self.judge = make_judge("judge01")
        self.athlete = make_athlete("athlete01", student_no="20230001")
        grant_user_manage("judge")
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))

    def assertRejected(self, response, message):
        body = self.assertEnvelope(response, 409, message=message)
        self.assertEqual(body["data"]["reason"], message, "409 的 data 应含 reason")

    def test_可以维护普通账号(self):
        created = self.assertSuccess(self.client.post(USERS_URL, judge_payload()), 201)
        self.assertEqual(created["role"], "judge")
        self.assertSuccess(
            self.client.put(
                detail_url(self.athlete), account_payload(self.athlete, real_name="改名")
            )
        )
        self.assertSuccess(self.client.patch(status_url(self.athlete), {"status": 0}))
        self.assertSuccess(self.client.delete(detail_url(self.athlete)), 200, message="删除成功")

    def test_不能新增管理员账号(self):
        self.assertRejected(
            self.client.post(USERS_URL, judge_payload(role="admin")), "管理员账号只能由管理员创建"
        )
        self.assertFalse(User.objects.filter(username="judge09").exists(), "被拒后不应创建账号")

    def test_不能修改管理员账号(self):
        self.assertRejected(
            self.client.put(detail_url(self.admin), account_payload(self.admin, real_name="篡改")),
            "管理员账号只能由管理员修改，也只有管理员能把账号设为管理员",
        )
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.real_name, "测试admin")

    def test_不能启用或禁用管理员账号(self):
        self.assertRejected(
            self.client.patch(status_url(self.admin), {"status": 0}),
            "管理员账号只能由管理员启用或禁用",
        )
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.status, User.Status.ENABLED)

    def test_不能删除管理员账号(self):
        self.assertRejected(
            self.client.delete(detail_url(self.admin)), "管理员账号只能由管理员删除"
        )
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_不能把别的账号设为管理员(self):
        self.assertRejected(
            self.client.put(detail_url(self.athlete), account_payload(self.athlete, role="admin")),
            "管理员账号只能由管理员修改，也只有管理员能把账号设为管理员",
        )
        self.athlete.refresh_from_db()
        self.assertEqual(self.athlete.role.code, "athlete")

    def test_管理员自己仍可新增管理员账号(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        created = self.assertSuccess(
            self.client.post(USERS_URL, judge_payload(role="admin", username="admin02")), 201
        )
        self.assertEqual(created["role"], "admin")


class CreateAdminWithoutActorTest(TestCase):
    """不经接口的新增账号（没有发起人）：部署命令建初始管理员走这条路"""

    def create_admin(self, **overrides):
        fields = {
            "username": "admin",
            "password": DEFAULT_PASSWORD,
            "role": Role.objects.get(code=Role.Codes.ADMIN),
            "real_name": "系统管理员",
        }
        fields.update(overrides)
        return AccountService.create(**fields)

    def test_没有发起人时可以建管理员账号(self):
        user = self.create_admin()
        self.assertEqual(user.pk, User.objects.get(username="admin").pk)
        self.assertEqual(user.role.code, Role.Codes.ADMIN)
        self.assertTrue(user.check_password(DEFAULT_PASSWORD))

    def test_发起人不是管理员时仍不能建管理员账号(self):
        for actor in (make_judge("judge01"), make_athlete("athlete01", student_no="20230001")):
            with self.subTest(role=actor.role.code):
                with self.assertRaises(BusinessError) as caught:
                    self.create_admin(actor=actor)
                self.assertEqual(str(caught.exception), "管理员账号只能由管理员创建")
        self.assertFalse(User.objects.filter(username="admin").exists())

    def test_发起人是管理员时可以建管理员账号(self):
        user = self.create_admin(actor=make_admin("root"))
        self.assertEqual(user.role.code, Role.Codes.ADMIN)
