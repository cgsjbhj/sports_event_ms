"""角色权限：/users 系列接口只有管理员可用（F-04，表 3-2「用户账号与角色管理」）。

管理员拥有全部权限；运动员、裁判没有 user.manage，访问应 403；未登录 401。
"""

from rest_framework.test import APITestCase

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import (
    USERS_URL,
    EnvelopeAssertions,
    bearer,
    detail_url,
    make_admin,
    make_athlete,
    make_judge,
    status_url,
)


def user_actions(target):
    """/users 系列的五个操作，target 用作路径里的 id"""
    return [
        ("get", USERS_URL, None),
        ("post", USERS_URL, {"username": "newuser"}),
        ("put", detail_url(target), {"real_name": "x"}),
        ("patch", status_url(target), {"status": 0}),
        ("delete", detail_url(target), None),
    ]


def call(client, method, url, data):
    return getattr(client, method)(url, data) if data is not None else getattr(client, method)(url)


class UserApiPermissionTest(APITestCase, EnvelopeAssertions):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.judge = make_judge("judge01")
        cls.athlete = make_athlete("athlete01", student_no="20230001")

    def test_管理员访问users系列都能通过权限检查(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        for method, url, data in user_actions(self.athlete):
            with self.subTest(method=method, url=url):
                response = call(self.client, method, url, data)
                self.assertNotIn(
                    response.status_code, (401, 403), f"管理员应通过权限检查：{response.json()}"
                )

    def test_改动其他角色的权限后管理员仍能访问users系列(self):
        # 给裁判加上 user.manage、清空运动员的权限，管理员的权限不受影响
        judge_role = Role.objects.get(code="judge")
        judge_role.permissions.add(Permission.objects.get(code="user.manage"))
        Role.objects.get(code="athlete").permissions.clear()
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        for method, url, data in user_actions(self.athlete):
            with self.subTest(method=method, url=url):
                response = call(self.client, method, url, data)
                self.assertNotIn(
                    response.status_code, (401, 403), f"管理员固定拥有全部权限：{response.json()}"
                )

    def test_运动员访问users系列返回403(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        for method, url, data in user_actions(self.judge):
            with self.subTest(method=method, url=url):
                self.assertEnvelope(call(self.client, method, url, data), 403, message="无权限访问")

    def test_裁判访问users系列返回403(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        for method, url, data in user_actions(self.athlete):
            with self.subTest(method=method, url=url):
                self.assertEnvelope(call(self.client, method, url, data), 403, message="无权限访问")

    def test_未登录访问users系列返回401(self):
        for method, url, data in user_actions(self.athlete):
            with self.subTest(method=method, url=url):
                self.assertEnvelope(call(self.client, method, url, data), 401, message="请先登录")
