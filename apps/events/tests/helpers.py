"""赛事模块的测试辅助：数据工厂、请求体与地址。"""

from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.tests.helpers import (
    DEFAULT_PASSWORD,
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
)
from apps.events.models import Event, EventItem
from apps.registrations.models import Registration

EVENTS_URL = "/api/v1/events"
ITEMS_URL = "/api/v1/items"
MISSING_ID = 999999


def days_from_today(days):
    """相对今天偏移 days 天的日期"""
    return timezone.localdate() + timedelta(days=days)


def hours_from_now(hours):
    """相对现在偏移 hours 小时的时间"""
    return timezone.now() + timedelta(hours=hours)


def make_event(
    name,
    *,
    start=30,
    end=None,
    status=Event.Status.NOT_STARTED,
    reg_start=None,
    reg_deadline=None,
    venue=None,
    organizer=None,
    description=None,
    created_by=None,
):
    """直接造一场赛事，不走接口（接口保存时会按日期自动变更状态）。

    start、end 是相对今天的天数，end 缺省为开赛次日；reg_start、reg_deadline 是相对现在的小时数，
    None 表示不填。
    """
    return Event.objects.create(
        name=name,
        start_date=days_from_today(start),
        end_date=days_from_today(end if end is not None else start + 1),
        venue=venue,
        organizer=organizer,
        reg_start=hours_from_now(reg_start) if reg_start is not None else None,
        reg_deadline=hours_from_now(reg_deadline) if reg_deadline is not None else None,
        status=status,
        description=description,
        created_by=created_by,
    )


def make_open_event(name, *, start=30, **kwargs):
    """一场正在报名的赛事：报名一天前开始、五天后截止，状态为报名中"""
    return make_event(
        name,
        start=start,
        status=Event.Status.REGISTERING,
        reg_start=-24,
        reg_deadline=24 * 5,
        **kwargs,
    )


def make_item(
    event,
    name="男子 100 米",
    *,
    group_name="男子组",
    max_entries=3,
    rank_rule=EventItem.RankRule.ASC,
    unit=EventItem.Unit.SECOND,
    format=None,
    rule=None,
):
    """造一个比赛项目，缺省限报 3 人"""
    return EventItem.objects.create(
        event=event,
        name=name,
        group_name=group_name,
        format=format,
        rank_rule=rank_rule,
        unit=unit,
        max_entries=max_entries,
        rule=rule,
    )


def make_registration(
    user,
    item,
    *,
    status=Registration.Status.PENDING,
    unit="信息工程学院",
    reviewer=None,
    remark=None,
    reg_no=None,
):
    """直接造一条报名记录（绕过提交时的校验），用来造已占满、已有报名等数据。

    编号缺省用 T 打头，与正式的 BM 编号区分开，不影响按日期取流水的测试；需要时可用 reg_no 指定。
    给了 reviewer 的时间接当成已审核：记上审核人与审核时间。
    """
    make_registration.sequence += 1
    return Registration.objects.create(
        reg_no=reg_no or f"T{make_registration.sequence:08d}",
        item=item,
        user=user,
        unit=unit,
        status=status,
        reviewer=reviewer,
        review_remark=remark,
        reviewed_at=timezone.now() if reviewer else None,
    )


make_registration.sequence = 0


def detail_url(event):
    return f"{EVENTS_URL}/{event.pk}"


def items_url(event):
    return f"{EVENTS_URL}/{event.pk}/items"


def item_url(item):
    return f"{ITEMS_URL}/{item.pk}"


def event_payload(**overrides):
    """一份合法的发布赛事请求体：30 天后开赛，10 天后开始报名，开赛前一天截止"""
    payload = {
        "name": "2027 年校春季田径运动会",
        "start_date": days_from_today(30).isoformat(),
        "end_date": days_from_today(31).isoformat(),
        "venue": "校田径场",
        "organizer": "校体育运动委员会",
        "reg_start": f"{days_from_today(10)}T09:00:00",
        "reg_deadline": f"{days_from_today(29)}T23:59:59",
        "status": Event.Status.NOT_STARTED,
        "description": "面向全校学生的年度田径运动会",
    }
    payload.update(overrides)
    return payload


def item_payload(**overrides):
    """一份合法的新增比赛项目请求体"""
    payload = {
        "name": "男子 100 米",
        "group_name": "男子组",
        "format": "预赛 + 决赛",
        "rank_rule": "asc",
        "unit": "秒",
        "max_entries": 100,
        "rule": "按预赛成绩取前 8 名进入决赛",
    }
    payload.update(overrides)
    return payload


class AdminApiTest(APITestCase, EnvelopeAssertions):
    """以管理员身份调用接口。

    数据集：管理员、运动员各 1 人；一场正在报名的赛事（管理员创建），下设三个项目：
    男子 100 米、男子跳远、男子铅球（限报 2 人）。
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.athlete = make_athlete(
            "athlete01",
            real_name="张三",
            student_no="20230001",
            unit="体育学院",
            password=DEFAULT_PASSWORD,
        )
        cls.event = make_open_event("2026 年校秋季田径运动会", created_by=cls.admin)
        cls.sprint = make_item(cls.event, "男子 100 米", format="预赛 + 决赛")
        cls.long_jump = make_item(
            cls.event, "男子跳远", unit=EventItem.Unit.METER, rank_rule=EventItem.RankRule.DESC
        )
        cls.shot_put = make_item(cls.event, "男子铅球", max_entries=2)

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def login_as(self, user):
        """把默认客户端换成以 user 的身份调用"""
        self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
