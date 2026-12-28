"""赛程模块的测试辅助：地址、请求体与公共的数据集。数据工厂复用 apps.events.tests.helpers。"""

from datetime import datetime, time

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.tests.helpers import (
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.events.tests.helpers import days_from_today, make_event, make_item, make_registration
from apps.registrations.models import Registration
from apps.schedules.models import Schedule

SCHEDULES_URL = "/api/v1/schedules"
MY_SCHEDULES_URL = "/api/v1/schedules/my"
JUDGE_SCHEDULES_URL = "/api/v1/schedules/judge"
MISSING_ID = 999999

APPROVED = Registration.Status.APPROVED
PENDING_REG = Registration.Status.PENDING
REJECTED = Registration.Status.REJECTED


def local_datetime(day, hour=9, minute=0):
    """某个日期的本地时间（北京时间）"""
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


def at(days, hour=9, minute=0):
    """相对今天偏移 days 天的本地时间"""
    return local_datetime(days_from_today(days), hour, minute)


def detail_url(schedule):
    return f"{SCHEDULES_URL}/{schedule.pk}"


def results_url(schedule):
    return f"{detail_url(schedule)}/results"


def arrange_payload(item, judge, start, **overrides):
    """一份合法的编排赛程请求体"""
    payload = {
        "item_id": item.pk,
        "round": "预赛",
        "start_time": start.isoformat(),
        "duration_minutes": 30,
        "venue": "径赛跑道",
        "judge": judge.pk,
    }
    payload.update(overrides)
    return payload


def make_schedule(
    item,
    start,
    judge,
    *,
    round="预赛",
    heat_no=1,
    venue="径赛跑道",
    duration=30,
    published=1,
    status=None,
    result_status=None,
    participants=(),
):
    """直接造一场赛程（绕过编排时的校验），participants 是参赛的报名；返回赛程。

    编号用 T 打头，不占用正式的 KC 编号。
    """
    make_schedule.sequence += 1
    schedule = Schedule.objects.create(
        schedule_no=f"T-S{make_schedule.sequence:05d}",
        item=item,
        round=round,
        heat_no=heat_no,
        start_time=start,
        venue=venue,
        judge=judge,
        duration_minutes=duration,
        published=published,
        status=status or Schedule.Status.NOT_STARTED,
        result_status=result_status or Schedule.ResultStatus.NONE,
    )
    for registration in participants:
        schedule.results.create(registration=registration)
    return schedule


make_schedule.sequence = 0


class ScheduleApiTest(APITestCase, EnvelopeAssertions):
    """self.client 以管理员身份调用。

    数据集：管理员、裁判 2 人（judge01、judge02）、运动员 8 人（athlete01 至 athlete08）；
    一场赛事在 10 天后开赛、比 2 天，下设径赛项目「男子 100 米」（用时短者在前）
    与田赛项目「男子跳远」（成绩大者在前）。100 米上有 6 条已通过、1 条待审核、1 条已驳回的报名。
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.judge = make_judge("judge01", real_name="刘裁判")
        cls.judge2 = make_judge("judge02", real_name="陈裁判")
        cls.athletes = [
            make_athlete(f"athlete{i:02d}", real_name=f"运动员{i:02d}", student_no=f"2023{i:04d}")
            for i in range(1, 9)
        ]
        cls.event = make_event(
            "2026 年校秋季田径运动会",
            start=10,
            end=11,
            status="报名中",
            reg_start=-48,
            reg_deadline=48,
        )
        cls.sprint = make_item(cls.event, "男子 100 米", max_entries=50)
        cls.jump = make_item(cls.event, "男子跳远", unit="米", rank_rule="desc", max_entries=50)
        cls.approved = [
            make_registration(
                athlete, cls.sprint, status=APPROVED, reviewer=cls.admin, remark="通过"
            )
            for athlete in cls.athletes[:6]
        ]
        make_registration(cls.athletes[6], cls.sprint)
        make_registration(
            cls.athletes[7],
            cls.sprint,
            status=REJECTED,
            reviewer=cls.admin,
            remark="不符合参赛条件",
        )

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def assertRejected(self, response, reason):
        """业务规则拦下了请求：409，data 的 reason 说明原因；返回响应体"""
        body = self.assertEnvelope(response, 409)
        self.assertEqual(body["data"]["reason"], reason)
        return body
