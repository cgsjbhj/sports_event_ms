"""公告模块的测试辅助：数据工厂、请求体与地址。"""

from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.tests.helpers import (
    DEFAULT_PASSWORD,
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.events.tests.helpers import make_open_event
from apps.notices.models import Notice

NOTICES_URL = "/api/v1/notices"
MISSING_ID = 999999
DEFAULT_CONTENT = "因上午径赛项目比赛延时，原定 13:30 开始的男子 800 米预赛调整至 15:50 开始。"
# 带空行的多行正文：验证换行原样入库、原样返回
MULTILINE_CONTENT = (
    "各学院、各位裁判、各位运动员：\n\n因比赛延时，男子 800 米预赛调整至 15:50 开始。\n\n特此通知。"
)


def detail_url(notice):
    """公告详情的地址；给出公告对象或编号都行"""
    return f"{NOTICES_URL}/{getattr(notice, 'pk', notice)}"


def hours_from_now(hours):
    """相对现在偏移 hours 小时的时间"""
    return timezone.now() + timedelta(hours=hours)


def iso(value):
    """带时区的时间按接口输出的格式写成字符串"""
    return timezone.localtime(value).isoformat()


def titles(data):
    return [notice["title"] for notice in data["results"]]


def make_notice(
    title,
    *,
    created_by,
    status=Notice.Status.PUBLISHED,
    is_top=0,
    event=None,
    published_at=-24,
    content=DEFAULT_CONTENT,
):
    """直接造一条公告，不走接口（接口在发布时才记发布时间）。

    已发布的公告带发布时间 published_at，它是相对现在的小时数；草稿没有发布时间。
    """
    published = status == Notice.Status.PUBLISHED
    return Notice.objects.create(
        title=title,
        content=content,
        event=event,
        is_top=is_top,
        status=status,
        published_at=hours_from_now(published_at) if published else None,
        created_by=created_by,
    )


def notice_payload(**overrides):
    """一份合法的发布公告请求体：不关联赛事、不置顶"""
    payload = {
        "title": "关于运动会部分项目比赛时间调整的通知",
        "content": (
            "各学院、各位裁判、各位运动员：\n\n"
            "因上午径赛项目比赛延时，原定 13:30 开始的男子 800 米预赛调整至 15:50 开始。"
        ),
        "is_top": False,
        "status": Notice.Status.PUBLISHED,
    }
    payload.update(overrides)
    return payload


class AdminApiTest(APITestCase, EnvelopeAssertions):
    """以管理员身份调用接口。

    数据集：管理员、裁判、运动员各 1 人；一场正在报名的赛事（管理员创建）。公告由各用例自己造。
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.judge = make_judge("judge01", real_name="刘建国")
        cls.athlete = make_athlete(
            "athlete01",
            real_name="张三",
            student_no="20230001",
            password=DEFAULT_PASSWORD,
        )
        cls.event = make_open_event("2026 年校秋季田径运动会", created_by=cls.admin)

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
