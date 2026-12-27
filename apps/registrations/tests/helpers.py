"""报名模块的测试辅助：地址、请求体与公共的数据集。数据工厂复用 apps.events.tests.helpers。"""

from rest_framework.test import APIClient, APITestCase

from apps.accounts.tests.helpers import EnvelopeAssertions, bearer, make_admin, make_athlete
from apps.events.tests.helpers import make_event, make_item, make_open_event, make_registration  # noqa: F401

REGISTRATIONS_URL = "/api/v1/registrations"
MY_REGISTRATIONS_URL = "/api/v1/registrations/my"
MISSING_ID = 999999


def review_url(registration_id):
    return f"{REGISTRATIONS_URL}/{registration_id}/review"


def pk_of(value):
    """比赛项目对象或主键统一取主键"""
    return value.pk if hasattr(value, "pk") else value


def submit_payload(item_ids, **overrides):
    """一份提交报名的请求体。

    item_ids 是项目列表（元素可以是项目对象或主键），只报一个项目时可以直接传它。
    """
    items = item_ids if isinstance(item_ids, (list, tuple)) else [item_ids]
    payload = {"item_ids": [pk_of(value) for value in items]}
    payload.update(overrides)
    return payload


def client_as(user):
    """一个以 user 的身份调用接口的客户端"""
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=bearer(user))
    return client


class AthleteApiTest(APITestCase, EnvelopeAssertions):
    """以运动员 athlete01 的身份调用接口。

    数据集：管理员 admin（审核人）、运动员 athlete01 与另外 5 名运动员；一场正在报名的赛事
    （开赛在 10 天后，报名 1 天前开始、5 天后截止），下设四个项目：男子 100 米、男子 200 米、
    男子 400 米、男子跳远，各限报 3 人；另有一场同样在报名的赛事，下设男子 5 公里（限报 10 人）。
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.athlete = make_athlete(
            "athlete01", real_name="张三", student_no="20230001", unit="体育学院"
        )
        cls.others = [
            make_athlete(f"athlete{i:02d}", student_no=f"2023{i:04d}") for i in range(2, 7)
        ]
        cls.event = make_open_event("2026 年校秋季田径运动会", start=10)
        cls.sprint = make_item(cls.event, "男子 100 米")
        cls.double = make_item(cls.event, "男子 200 米")
        cls.quarter = make_item(cls.event, "男子 400 米")
        cls.long_jump = make_item(cls.event, "男子跳远")
        cls.other_event = make_open_event("2026 年校园冬季长跑赛", start=20)
        cls.other_item = make_item(cls.other_event, "男子 5 公里", max_entries=10)

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))

    def submit(self, item_ids, **overrides):
        return self.client.post(REGISTRATIONS_URL, submit_payload(item_ids, **overrides))

    def assertRejected(self, response, item, reason):
        """409「报名失败」，data 指出是哪个项目、什么原因（方案 6.3 节）；返回响应体"""
        body = self.assertEnvelope(response, 409, message="报名失败")
        self.assertEqual(body["data"]["item_id"], item.pk, "409 的 data 应指出未通过的项目")
        self.assertEqual(body["data"]["item_name"], item.name)
        self.assertEqual(body["data"]["reason"], reason)
        return body
