"""F-04 删除账号前的关联数据检查：名下有报名、赛事等业务数据的账号不能删除，应改为禁用。"""

from django.db.models import ProtectedError
from rest_framework.test import APITestCase
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from apps.accounts.models import User
from apps.accounts.tests.helpers import (
    EnvelopeAssertions,
    bearer,
    detail_url,
    make_admin,
    make_athlete,
)
from apps.accounts.tokens import AccessToken
from apps.events.tests.helpers import make_event, make_item, make_open_event, make_registration

HINT = "如需限制其使用，请改为禁用"


class UserDeleteGuardTest(APITestCase, EnvelopeAssertions):
    """self.client 以管理员 admin 的身份调用。

    数据集：副管理员 admin02，运动员 athlete01、athlete02；
    一场正在报名的赛事（admin 创建）下设 100 米、200 米。
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.admin02 = make_admin("admin02")
        cls.athlete = make_athlete("athlete01", student_no="20230001")
        cls.athlete02 = make_athlete("athlete02", student_no="20230002")
        cls.event = make_open_event("2026 年校秋季田径运动会", created_by=cls.admin)
        cls.sprint = make_item(cls.event, "男子 100 米")
        cls.double = make_item(cls.event, "男子 200 米")

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def assertBlocked(self, user, detail):
        """删除被拒：409，提示里写明名下有什么数据、应改为禁用；返回响应体"""
        body = self.assertEnvelope(self.client.delete(detail_url(user)), 409)
        self.assertIn(detail, body["message"])
        self.assertIn(HINT, body["message"])
        self.assertEqual(body["data"]["user_id"], user.pk)
        self.assertEqual(body["data"]["reason"], body["message"])
        self.assertTrue(User.objects.filter(pk=user.pk).exists(), "被拒绝的删除不应生效")
        return body

    def test_没有业务数据的账号可以删除(self):
        self.assertSuccess(self.client.delete(detail_url(self.athlete02)), 200, message="删除成功")
        self.assertFalse(User.objects.filter(pk=self.athlete02.pk).exists())

    def test_登录过但没有业务数据的账号仍可以删除(self):
        # 登录会留下令牌记录；它不是业务数据，不应拦住删除
        AccessToken.for_user(self.athlete02)
        self.assertTrue(OutstandingToken.objects.filter(user=self.athlete02).exists())
        self.assertSuccess(self.client.delete(detail_url(self.athlete02)), 200, message="删除成功")
        self.assertFalse(User.objects.filter(pk=self.athlete02.pk).exists())
        self.assertFalse(OutstandingToken.objects.filter(user_id=self.athlete02.pk).exists())

    def test_提示里只列业务数据(self):
        make_registration(self.athlete, self.sprint)
        AccessToken.for_user(self.athlete)
        body = self.assertBlocked(self.athlete, "1 条报名")
        self.assertEqual(
            body["message"], "该账号名下有 1 条报名，不能删除；如需限制其使用，请改为禁用"
        )
        self.assertNotIn("Token", body["message"], "第三方应用的记录不应出现在提示里")

    def test_有报名记录的账号不能删除(self):
        make_registration(self.athlete, self.sprint)
        self.assertBlocked(self.athlete, "1 条报名")

    def test_有多条报名时写明条数(self):
        make_registration(self.athlete, self.sprint)
        make_registration(self.athlete, self.double)
        make_registration(self.athlete02, self.sprint)
        body = self.assertBlocked(self.athlete02, "1 条报名")
        self.assertNotIn("2 条", body["message"])
        self.assertBlocked(self.athlete, "2 条报名")

    def test_被驳回的报名也算业务数据(self):
        make_registration(self.athlete, self.sprint, status="已驳回", reviewer=self.admin)
        self.assertBlocked(self.athlete, "1 条报名")

    def test_审核过报名的账号不能删除(self):
        make_registration(self.athlete, self.sprint, status="已通过", reviewer=self.admin02)
        self.assertBlocked(self.admin02, "1 条报名")

    def test_创建过赛事的账号不能删除(self):
        make_event("2027 年校春季田径运动会", created_by=self.admin02)
        self.assertBlocked(self.admin02, "1 条赛事")

    def test_名下有多类数据时都列出来(self):
        make_registration(self.athlete, self.sprint)
        make_event("2027 年校春季田径运动会", created_by=self.athlete)
        self.assertBlocked(self.athlete, "1 条报名、1 条赛事")

    def test_删除其他账号不受影响(self):
        make_registration(self.athlete, self.sprint)
        self.assertSuccess(self.client.delete(detail_url(self.athlete02)), 200, message="删除成功")

    def test_名下有数据的账号仍可以禁用(self):
        make_registration(self.athlete, self.sprint)
        self.assertSuccess(self.client.patch(f"{detail_url(self.athlete)}/status", {"status": 0}))

    def test_数据库层也不允许连带删除业务数据(self):
        make_registration(self.athlete, self.sprint)
        with self.assertRaises(ProtectedError):
            self.athlete.delete()
        self.assertTrue(User.objects.filter(pk=self.athlete.pk).exists())
        self.assertEqual(self.sprint.registrations.count(), 1)
