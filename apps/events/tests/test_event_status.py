"""赛事状态的自动变更。

规则是 EventService.auto_status；定时任务是 refresh_status，由管理命令 update_event_status 调用。

规则部分用不落库的赛事对象和一个固定的判断时刻，不连数据库。
"""

from datetime import date, datetime, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from apps.events.models import Event
from apps.events.services import EventService
from apps.events.tests.helpers import days_from_today

SHANGHAI = ZoneInfo("Asia/Shanghai")
UTC = ZoneInfo("UTC")
# 固定的判断时刻：2026-11-10 10:00（北京时间）
NOW = datetime(2026, 11, 10, 10, 0, tzinfo=SHANGHAI)
NOT_STARTED = Event.Status.NOT_STARTED
REGISTERING = Event.Status.REGISTERING
IN_PROGRESS = Event.Status.IN_PROGRESS
FINISHED = Event.Status.FINISHED


def at(day, hour=0, minute=0, second=0):
    """2026 年 11 月 day 日 moment 的北京时间"""
    return datetime(2026, 11, day, hour, minute, second, tzinfo=SHANGHAI)


def event_fields(**overrides):
    """一场赛事的字段。

    缺省在 2026-11-14 至 11-15 比赛、状态为未开始、不填报名时间；
    open_registration=True 时报名时间为 11-01 至 11-13（判断时刻仍在报名时间之内）。
    """
    fields = dict(
        name="运动会",
        start_date=date(2026, 11, 14),
        end_date=date(2026, 11, 15),
        status=NOT_STARTED,
        reg_start=None,
        reg_deadline=None,
    )
    if overrides.pop("open_registration", False):
        fields.update(reg_start=at(1), reg_deadline=at(13, 23, 59, 59))
    fields.update(overrides)
    return fields


def event(**overrides):
    """一场不落库的赛事"""
    return Event(**event_fields(**overrides))


def create_event(name, **overrides):
    """直接造一场赛事（不走接口，状态不会被自动变更）"""
    return Event.objects.create(**event_fields(name=name, **overrides))


def auto_status(event_obj, now=NOW):
    return EventService.auto_status(event_obj, now)


class FinishedRuleTest(SimpleTestCase):
    """过了结束日期 → 已结束"""

    def test_过了结束日期后转为已结束(self):
        for status in (NOT_STARTED, REGISTERING, IN_PROGRESS):
            with self.subTest(status=status):
                event_obj = event(end_date=date(2026, 11, 9), status=status)
                self.assertEqual(auto_status(event_obj), FINISHED)

    def test_结束日期当天还没结束(self):
        event_obj = event(end_date=date(2026, 11, 10), status=IN_PROGRESS)
        self.assertIsNone(auto_status(event_obj))

    def test_已经结束的赛事保持不变(self):
        self.assertIsNone(auto_status(event(end_date=date(2026, 11, 9), status=FINISHED)))


class InProgressRuleTest(SimpleTestCase):
    """比赛日期之内 → 进行中"""

    def test_开赛当天转为进行中(self):
        for status in (NOT_STARTED, REGISTERING):
            with self.subTest(status=status):
                self.assertEqual(
                    auto_status(event(start_date=date(2026, 11, 10), status=status)), IN_PROGRESS
                )

    def test_比赛日期中间转为进行中(self):
        event_obj = event(start_date=date(2026, 11, 1), end_date=date(2026, 11, 20))
        self.assertEqual(auto_status(event_obj), IN_PROGRESS)

    def test_还没到开始日期时保持未开始(self):
        self.assertIsNone(auto_status(event()))

    def test_手动提前结束的赛事在日期之内不会被改回(self):
        event_obj = event(start_date=date(2026, 11, 1), status=FINISHED)
        self.assertIsNone(auto_status(event_obj))

    def test_进行中的赛事保持不变(self):
        self.assertIsNone(auto_status(event(start_date=date(2026, 11, 10), status=IN_PROGRESS)))


class OpenRegistrationRuleTest(SimpleTestCase):
    """未开始 + 已到报名开始时间且未过截止时间 → 报名中"""

    def test_到了报名开始时间转为报名中(self):
        event_obj = event(reg_start=at(10, 9), reg_deadline=at(13, 23, 59, 59))
        self.assertEqual(auto_status(event_obj), REGISTERING)

    def test_报名开始时间当刻即为报名中(self):
        event_obj = event(reg_start=NOW, reg_deadline=at(13, 23, 59, 59))
        self.assertEqual(auto_status(event_obj), REGISTERING)

    def test_还没到报名开始时间时保持未开始(self):
        event_obj = event(reg_start=at(10, 10, 0, 1), reg_deadline=at(13, 23, 59, 59))
        self.assertIsNone(auto_status(event_obj))

    def test_到了报名开始时间但已过截止时间时仍是未开始(self):
        event_obj = event(reg_start=at(1), reg_deadline=at(5))
        self.assertIsNone(auto_status(event_obj))

    def test_截止时间当刻仍算在报名时间之内(self):
        event_obj = event(reg_start=at(1), reg_deadline=NOW)
        self.assertEqual(auto_status(event_obj), REGISTERING)

    def test_到了报名开始时间但没有截止时间时仍是未开始(self):
        self.assertIsNone(auto_status(event(reg_start=at(1))))


class CloseRegistrationRuleTest(SimpleTestCase):
    """报名中 + 已过报名截止时间 → 未开始"""

    def test_过了报名截止时间转回未开始(self):
        event_obj = event(status=REGISTERING, reg_start=at(1), reg_deadline=at(10, 9, 59, 59))
        self.assertEqual(auto_status(event_obj), NOT_STARTED)

    def test_截止时间当刻仍是报名中(self):
        event_obj = event(status=REGISTERING, reg_start=at(1), reg_deadline=NOW)
        self.assertIsNone(auto_status(event_obj))

    def test_没过截止时间时保持报名中(self):
        event_obj = event(status=REGISTERING, open_registration=True)
        self.assertIsNone(auto_status(event_obj))

    def test_没有截止时间时转回未开始(self):
        event_obj = event(status=REGISTERING, reg_start=at(1))
        self.assertEqual(auto_status(event_obj), NOT_STARTED)

    def test_截止之后开赛的赛事转为进行中而不是未开始(self):
        event_obj = event(
            status=REGISTERING,
            start_date=date(2026, 11, 10),
            reg_start=at(1),
            reg_deadline=at(9, 23, 59, 59),
        )
        self.assertEqual(auto_status(event_obj), IN_PROGRESS)


class LocalDateTest(SimpleTestCase):
    """按北京时间判断「今天」，不按 UTC 日期"""

    def test_北京时间过了零点即算开赛当天(self):
        beijing_nov_14_0030 = datetime(2026, 11, 13, 16, 30, tzinfo=UTC)
        self.assertEqual(auto_status(event(), beijing_nov_14_0030), IN_PROGRESS)

    def test_北京时间还没到零点不算开赛当天(self):
        beijing_nov_13_2330 = datetime(2026, 11, 13, 15, 30, tzinfo=UTC)
        self.assertIsNone(auto_status(event(), beijing_nov_13_2330))

    def test_北京时间过了零点即算过了结束日期(self):
        beijing_nov_16_0030 = datetime(2026, 11, 15, 16, 30, tzinfo=UTC)
        event_obj = event(status=IN_PROGRESS)
        self.assertEqual(auto_status(event_obj, beijing_nov_16_0030), FINISHED)


class RefreshStatusTest(TestCase):
    """数据集：5 场赛事，判断时刻固定为 NOW（11-10 10:00）"""

    @classmethod
    def setUpTestData(cls):
        cls.started = create_event("今天开赛", start_date=date(2026, 11, 10))
        cls.opened = create_event("报名开放", reg_start=at(10, 9), reg_deadline=at(13, 23, 59, 59))
        cls.closed = create_event(
            "报名截止", status=REGISTERING, reg_start=at(1), reg_deadline=at(10, 9)
        )
        cls.finished = create_event(
            "已经结束",
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 9),
            status=IN_PROGRESS,
        )
        cls.unchanged = create_event("保持不变")

    def statuses(self):
        return dict(Event.objects.values_list("name", "status"))

    def test_对全部赛事执行变更并写入库(self):
        EventService.refresh_status(now=NOW)
        self.assertEqual(
            self.statuses(),
            {
                "今天开赛": "进行中",
                "报名开放": "报名中",
                "报名截止": "未开始",
                "已经结束": "已结束",
                "保持不变": "未开始",
            },
        )

    def test_返回变更过的赛事与它们的原状态(self):
        changed = EventService.refresh_status(now=NOW)
        previous = {event_obj.name: old for event_obj, old in changed}
        self.assertEqual(
            previous,
            {
                "今天开赛": NOT_STARTED,
                "报名开放": NOT_STARTED,
                "报名截止": REGISTERING,
                "已经结束": IN_PROGRESS,
            },
        )

    def test_返回的赛事对象上是变更后的状态(self):
        changed = EventService.refresh_status(now=NOW)
        self.assertEqual(
            {event_obj.status for event_obj, _ in changed},
            {"进行中", "报名中", "未开始", "已结束"},
        )

    def test_重复执行不再变更(self):
        EventService.refresh_status(now=NOW)
        self.assertEqual(EventService.refresh_status(now=NOW), [])
        self.assertEqual(EventService.refresh_status(now=NOW), [])

    def test_不带now时按当前时间判断(self):
        today = create_event(
            "今天开赛的另一场", start_date=days_from_today(0), end_date=days_from_today(1)
        )
        EventService.refresh_status()
        today.refresh_from_db()
        self.assertEqual(today.status, IN_PROGRESS)


class UpdateEventStatusCommandTest(TestCase):
    def run_command(self):
        output = StringIO()
        call_command("update_event_status", stdout=output)
        return output.getvalue()

    def test_管理命令更新赛事状态并列出变更(self):
        today = create_event("今天开赛", start_date=days_from_today(0), end_date=days_from_today(1))
        create_event("下月开赛", start_date=days_from_today(30), end_date=days_from_today(31))
        output = self.run_command()
        today.refresh_from_db()
        self.assertEqual(today.status, IN_PROGRESS)
        self.assertIn("《今天开赛》：未开始 → 进行中", output)
        self.assertIn("已变更 1 场赛事的状态", output)

    def test_没有需要变更时输出提示(self):
        create_event("下月开赛", start_date=days_from_today(30), end_date=days_from_today(31))
        output = self.run_command()
        self.assertIn("没有需要变更状态的赛事", output)
        self.assertNotIn("已变更", output)

    def test_重复执行不会再次变更(self):
        create_event(
            "报名已截止",
            status=REGISTERING,
            reg_start=timezone.now() - timedelta(days=2),
            reg_deadline=timezone.now() - timedelta(days=1),
        )
        self.assertIn("已变更 1 场赛事的状态", self.run_command())
        self.assertIn("没有需要变更状态的赛事", self.run_command())
