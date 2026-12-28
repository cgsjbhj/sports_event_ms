"""F-07 赛事浏览：GET /events、GET /events/{id}，公开接口，不需要登录。"""

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from apps.accounts.tests.helpers import EnvelopeAssertions, make_athlete
from apps.events.models import Event, EventItem
from apps.events.tests.helpers import (
    EVENTS_URL,
    MISSING_ID,
    days_from_today,
    detail_url,
    make_event,
    make_item,
    make_open_event,
    make_registration,
)
from apps.registrations.models import Registration

EVENT_KEYS = {
    "id",
    "name",
    "start_date",
    "end_date",
    "venue",
    "organizer",
    "reg_start",
    "reg_deadline",
    "status",
    "description",
    "item_count",
    "registration_count",
    "registration_open",
    "registration_state",
    "registration_closed_reason",
}
ITEM_KEYS = {
    "id",
    "event",
    "name",
    "group_name",
    "format",
    "rank_rule",
    "rank_rule_label",
    "unit",
    "max_entries",
    "registered",
    "is_full",
    "rule",
}


def names(data):
    return [event["name"] for event in data["results"]]


class EventListTest(APITestCase, EnvelopeAssertions):
    """不登录调用。数据集：进行中 1 场、报名中 2 场、未开始 1 场、已结束 2 场"""

    @classmethod
    def setUpTestData(cls):
        cls.in_progress = make_event("运动会", start=0, end=1, status=Event.Status.IN_PROGRESS)
        cls.registering_soon = make_event("冬季长跑赛", start=5, status=Event.Status.REGISTERING)
        cls.registering_later = make_event("乒乓球赛", start=10, status=Event.Status.REGISTERING)
        cls.not_started = make_event("春季运动会", start=20, status=Event.Status.NOT_STARTED)
        cls.finished_recent = make_event("篮球赛", start=-10, end=-9, status=Event.Status.FINISHED)
        cls.finished_old = make_event(
            "去年运动会", start=-40, end=-39, status=Event.Status.FINISHED
        )

    def test_不登录也能浏览赛事列表(self):
        data = self.assertSuccess(self.client.get(EVENTS_URL))
        self.assertEqual(data["count"], 6)

    def test_带着无效的Token也能浏览(self):
        # 公开接口不解析 Token，Token 过期的访客不会被弹到登录页
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
        data = self.assertSuccess(self.client.get(EVENTS_URL))
        self.assertEqual(data["count"], 6)

    def test_data含count_next_previous_results(self):
        data = self.assertSuccess(self.client.get(EVENTS_URL))
        self.assertEqual(
            set(data), {"count", "next", "previous", "results"}, "分页 data 的键应符合方案 6.1 节"
        )

    def test_赛事项含约定的字段(self):
        event = self.assertSuccess(self.client.get(EVENTS_URL))["results"][0]
        self.assertEqual(set(event), EVENT_KEYS, "赛事项的字段不符合约定")

    def test_赛事项的字段取值(self):
        self.in_progress.venue = "校田径场"
        self.in_progress.organizer = "校体育运动委员会"
        self.in_progress.save()
        event = self.assertSuccess(self.client.get(EVENTS_URL))["results"][0]
        self.assertEqual(event["id"], self.in_progress.pk)
        self.assertEqual(event["name"], "运动会")
        self.assertEqual(event["start_date"], days_from_today(0).isoformat())
        self.assertEqual(event["end_date"], days_from_today(1).isoformat())
        self.assertEqual(event["venue"], "校田径场")
        self.assertEqual(event["organizer"], "校体育运动委员会")
        self.assertEqual(event["status"], "进行中")
        self.assertIsNone(event["description"])
        self.assertEqual(event["item_count"], 0)
        self.assertEqual(event["registration_count"], 0)

    def test_列表按状态与开赛日期排序(self):
        data = self.assertSuccess(self.client.get(EVENTS_URL))
        self.assertEqual(
            names(data),
            ["运动会", "冬季长跑赛", "乒乓球赛", "春季运动会", "篮球赛", "去年运动会"],
            "应为 进行中 → 报名中 → 未开始 → 已结束；"
            "未结束的按开始日期升序，已结束的按开始日期降序",
        )

    def test_按状态筛选(self):
        data = self.assertSuccess(self.client.get(EVENTS_URL, {"status": "报名中"}))
        self.assertEqual(names(data), ["冬季长跑赛", "乒乓球赛"])

    def test_筛选取每一种状态都只返回该状态的赛事(self):
        for status, expected in (
            ("进行中", ["运动会"]),
            ("未开始", ["春季运动会"]),
            ("已结束", ["篮球赛", "去年运动会"]),
        ):
            with self.subTest(status=status):
                data = self.assertSuccess(self.client.get(EVENTS_URL, {"status": status}))
                self.assertEqual(names(data), expected)

    def test_状态为空串时按不筛选处理(self):
        data = self.assertSuccess(self.client.get(EVENTS_URL, {"status": ""}))
        self.assertEqual(data["count"], 6)

    def test_非法状态值返回400并指向status(self):
        self.assertFieldError(self.client.get(EVENTS_URL, {"status": "已取消"}), "status")

    def test_默认每页10条(self):
        self.assertEqual(len(self.assertSuccess(self.client.get(EVENTS_URL))["results"]), 6)

    def test_page_size改变每页条数且翻页链接保留它(self):
        data = self.assertSuccess(self.client.get(EVENTS_URL, {"page_size": 4}))
        self.assertEqual(len(data["results"]), 4)
        self.assertEqual(data["next"], "/api/v1/events?page=2&page_size=4")
        self.assertIsNone(data["previous"])
        second = self.assertSuccess(self.client.get("/api/v1/events?page=2&page_size=4"))
        self.assertEqual(len(second["results"]), 2)
        self.assertEqual(second["previous"], "/api/v1/events?page_size=4")
        self.assertIsNone(second["next"])

    def test_页码超出范围返回404(self):
        self.assertEnvelope(self.client.get(EVENTS_URL, {"page": 99}), 404)


class EmptyEventListTest(APITestCase, EnvelopeAssertions):
    """还没有任何赛事"""

    def test_列表为空且count为0(self):
        data = self.assertSuccess(self.client.get(EVENTS_URL))
        self.assertEqual(data["results"], [])
        self.assertEqual(data["count"], 0)
        self.assertIsNone(data["next"])


class EventDetailTest(APITestCase, EnvelopeAssertions):
    """不登录调用。

    数据集：6 名运动员；赛事「秋季运动会」下设 100 米、跳远、接力（限报 1 人）三个项目，
    另有一场赛事「另一场赛事」，各有一条报名。
    """

    @classmethod
    def setUpTestData(cls):
        cls.athletes = [
            make_athlete(f"athlete{i:02d}", student_no=f"2023{i:04d}") for i in range(1, 7)
        ]
        cls.event = make_open_event(
            "2026 年校秋季田径运动会",
            venue="校田径场",
            organizer="校体育运动委员会",
            description="年度田径运动会",
        )
        cls.sprint = make_item(cls.event, "男子 100 米", format="预赛 + 决赛", rule="取前 8 名")
        cls.long_jump = make_item(
            cls.event, "男子跳远", unit=EventItem.Unit.METER, rank_rule=EventItem.RankRule.DESC
        )
        cls.relay = make_item(cls.event, "4×100 米接力", max_entries=1)
        make_registration(cls.athletes[0], cls.sprint)
        make_registration(cls.athletes[1], cls.sprint, status=Registration.Status.APPROVED)
        make_registration(cls.athletes[2], cls.sprint, status=Registration.Status.REJECTED)
        make_registration(cls.athletes[3], cls.long_jump)
        make_registration(cls.athletes[4], cls.relay)
        other = make_open_event("另一场赛事")
        make_item(other, "男子单打")
        make_registration(cls.athletes[5], other.items.get())

    def get_detail(self, event=None):
        return self.assertSuccess(self.client.get(detail_url(event or self.event)))

    def test_详情含列表的全部字段与另外三个(self):
        data = self.get_detail()
        self.assertEqual(set(data), EVENT_KEYS | {"created_at", "items", "entry_limit"})

    def test_详情的基本字段(self):
        data = self.get_detail()
        self.assertEqual(data["name"], "2026 年校秋季田径运动会")
        self.assertEqual(data["venue"], "校田径场")
        self.assertEqual(data["organizer"], "校体育运动委员会")
        self.assertEqual(data["description"], "年度田径运动会")
        self.assertEqual(data["status"], "报名中")

    def test_详情的比赛项目按新增顺序排列且属于该赛事(self):
        items = self.get_detail()["items"]
        self.assertEqual(
            [item["id"] for item in items], [self.sprint.pk, self.long_jump.pk, self.relay.pk]
        )
        self.assertTrue(all(item["event"] == self.event.pk for item in items))

    def test_详情的比赛项目查询带排序(self):
        """比赛项目的查询带聚合注解，模型的默认排序因此不再生效（Django 5.2 实测），须显式排序。

        数据库沿 event_id 索引返回的恰好是主键顺序，只比对返回顺序分辨不出来，所以直接断言 SQL。
        """
        with CaptureQueriesContext(connection) as captured:
            self.get_detail()
        # 只看比赛项目列表那一条；赛事统计的查询也关联了比赛项目表
        grouped = [
            query["sql"]
            for query in captured.captured_queries
            if "FROM `sports_event_item`" in query["sql"] and "GROUP BY" in query["sql"]
        ]
        self.assertEqual(len(grouped), 1)
        self.assertIn("ORDER BY", grouped[0])
        ordering = grouped[0][grouped[0].index("ORDER BY") :]
        self.assertTrue(ordering.startswith("ORDER BY `sports_event_item`.`id`"), grouped[0])

    def test_比赛项目含约定的字段(self):
        for item in self.get_detail()["items"]:
            self.assertEqual(set(item), ITEM_KEYS, f"项目 {item.get('name')} 的字段不符合约定")

    def test_径赛项目的字段取值(self):
        item = self.get_detail()["items"][0]
        self.assertEqual(item["name"], "男子 100 米")
        self.assertEqual(item["group_name"], "男子组")
        self.assertEqual(item["format"], "预赛 + 决赛")
        self.assertEqual(item["rank_rule"], "asc")
        self.assertEqual(item["rank_rule_label"], "用时短者名次在前")
        self.assertEqual(item["unit"], "秒")
        self.assertEqual(item["max_entries"], 3)
        self.assertEqual(item["rule"], "取前 8 名")

    def test_田赛项目的字段取值(self):
        item = self.get_detail()["items"][1]
        self.assertEqual(item["rank_rule"], "desc")
        self.assertEqual(item["rank_rule_label"], "成绩大者名次在前")
        self.assertEqual(item["unit"], "米")
        self.assertIsNone(item["format"])
        self.assertIsNone(item["rule"])

    def test_已报人数只算待审核与已通过(self):
        items = self.get_detail()["items"]
        self.assertEqual(items[0]["registered"], 2, "100 米有 1 条待审核、1 条已通过、1 条已驳回")
        self.assertEqual(items[1]["registered"], 1)
        self.assertEqual(items[2]["registered"], 1)

    def test_达到限报人数的项目为已满(self):
        items = self.get_detail()["items"]
        self.assertTrue(items[2]["is_full"], "接力限报 1 人，已有 1 人报名")
        self.assertFalse(items[0]["is_full"], "100 米限报 3 人，已报 2 人")
        self.assertFalse(items[1]["is_full"])

    def test_项目数与报名人次只统计本赛事(self):
        data = self.get_detail()
        self.assertEqual(data["item_count"], 3)
        self.assertEqual(data["registration_count"], 4, "2 + 1 + 1 条占名额的报名")

    def test_详情带每人限报项数(self):
        self.assertEqual(self.get_detail()["entry_limit"], Registration.MAX_ITEMS_PER_EVENT)
        self.assertEqual(self.get_detail()["entry_limit"], 2)

    def test_没有项目的赛事详情里items为空(self):
        empty = make_event("空赛事")
        data = self.get_detail(empty)
        self.assertEqual(data["items"], [])
        self.assertEqual(data["item_count"], 0)

    def test_赛事不存在返回404(self):
        self.assertEnvelope(self.client.get(f"{EVENTS_URL}/{MISSING_ID}"), 404)

    def test_主键不是整数时返回404(self):
        self.assertEnvelope(self.client.get(f"{EVENTS_URL}/abc"), 404)

    def test_路径带末尾斜杠时返回404(self):
        self.assertEnvelope(self.client.get(f"{detail_url(self.event)}/"), 404)


class RegistrationOpenFlagTest(APITestCase, EnvelopeAssertions):
    """registration_open 按规则 R-01 判断现在能否报名"""

    @classmethod
    def setUpTestData(cls):
        cls.opened = make_event("开放中", reg_start=-24, reg_deadline=24)
        cls.not_yet = make_event("还没开始", reg_start=24, reg_deadline=72)
        cls.closed = make_event("已截止", reg_start=-72, reg_deadline=-24)
        cls.no_deadline = make_event("没填截止时间", reg_start=-24)

    def flags(self):
        return {
            event["name"]: event["registration_open"]
            for event in self.assertSuccess(self.client.get(EVENTS_URL))["results"]
        }

    def test_报名时间内为真(self):
        self.assertTrue(self.flags()["开放中"])

    def test_未到报名开始时间为假(self):
        self.assertFalse(self.flags()["还没开始"])

    def test_过了报名截止时间为假(self):
        self.assertFalse(self.flags()["已截止"])

    def test_没有报名截止时间为假(self):
        self.assertFalse(self.flags()["没填截止时间"])

    def test_没有填报名开始时间时只看截止时间(self):
        make_event("手动开放", reg_deadline=24)
        self.assertTrue(self.flags()["手动开放"])

    def reasons(self):
        return {
            event["name"]: event["registration_closed_reason"]
            for event in self.assertSuccess(self.client.get(EVENTS_URL))["results"]
        }

    def test_可以报名时原因为空串(self):
        self.assertEqual(self.reasons()["开放中"], "")

    def test_不能报名时给出原因(self):
        reasons = self.reasons()
        self.assertEqual(reasons["还没开始"], "尚未到报名时间")
        self.assertEqual(reasons["已截止"], "报名已截止")
        self.assertEqual(reasons["没填截止时间"], "该赛事未开放报名")

    def test_报名状态的编码(self):
        states = {
            event["name"]: event["registration_state"]
            for event in self.assertSuccess(self.client.get(EVENTS_URL))["results"]
        }
        self.assertEqual(
            states,
            {
                "开放中": "open",
                "还没开始": "not_started",
                "已截止": "closed",
                "没填截止时间": "not_open",
            },
        )

    def test_详情里也有该字段(self):
        self.assertTrue(
            self.assertSuccess(self.client.get(detail_url(self.opened)))["registration_open"]
        )
