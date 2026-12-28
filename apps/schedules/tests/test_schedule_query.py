"""F-14 赛程查询：GET /schedules（公开，已发布）、GET /schedules/my（本人）、
GET /schedules/judge（本人执裁）。规则 R-10：赛程只对已发布的数据开放查询，
未发布的赛程只有管理员可见。
"""

from datetime import timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import bearer
from apps.events.tests.helpers import days_from_today, make_event, make_item
from apps.schedules.models import Schedule
from apps.schedules.tests.helpers import (
    JUDGE_SCHEDULES_URL,
    MY_SCHEDULES_URL,
    SCHEDULES_URL,
    ScheduleApiTest,
    at,
    make_schedule,
)

DAY = 10
SCHEDULE_KEYS = {
    "id",
    "schedule_no",
    "event_id",
    "event_name",
    "item_id",
    "item_name",
    "group_name",
    "round",
    "heat_no",
    "round_label",
    "start_time",
    "end_time",
    "duration_minutes",
    "venue",
    "judge",
    "judge_name",
    "status",
    "published",
    "result_status",
    "participant_count",
    "entered_count",
    "created_at",
}


def ids(data):
    return [row["id"] for row in data["results"]]


class QueryApiTest(ScheduleApiTest):
    """在 ScheduleApiTest 的数据集上另有 4 场赛程：

    - first：100 米，第 1 个比赛日 09:00，judge01 执裁，已发布，6 人参加（athlete01 至 06）
    - second：100 米，第 1 个比赛日 10:00，judge02 执裁，已发布，2 人参加（athlete01、02）
    - hidden：跳远，第 1 个比赛日 14:00，judge01 执裁，未发布，athlete01 参加
    - third：100 米，第 2 个比赛日 09:00，judge01 执裁，已发布，2 人参加（athlete03、04）

    创建的次序故意打乱成 second、third、first、hidden，主键顺序（second < third < first < hidden）
    与开始时间顺序（first < second < hidden < third）不同：列表的排序一旦丢失，数据库按主键返回时
    顺序类的用例就会失败。按开始时间的先后创建的话，两种顺序恰好一致，用例分辨不出来。
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.second = make_schedule(
            cls.sprint, at(DAY, 10), cls.judge2, heat_no=2, participants=cls.approved[:2]
        )
        cls.third = make_schedule(
            cls.sprint, at(DAY + 1), cls.judge, participants=cls.approved[2:4]
        )
        cls.first = make_schedule(cls.sprint, at(DAY), cls.judge, participants=cls.approved)
        cls.hidden = make_schedule(
            cls.jump,
            at(DAY, 14),
            cls.judge,
            venue="田赛区",
            participants=cls.approved[:1],
            published=0,
        )


class PublicListTest(QueryApiTest):
    def setUp(self):
        self.client = APIClient()

    def test_默认只返回已发布的赛程并按开始时间排序(self):
        data = self.assertSuccess(self.client.get(SCHEDULES_URL))
        self.assertEqual(ids(data), [self.first.pk, self.second.pk, self.third.pk])

    def test_data含count_next_previous_results(self):
        data = self.assertSuccess(self.client.get(SCHEDULES_URL))
        self.assertEqual(set(data), {"count", "next", "previous", "results"})
        self.assertEqual(data["count"], 3)

    def test_赛程项含约定的字段(self):
        for row in self.assertSuccess(self.client.get(SCHEDULES_URL))["results"]:
            self.assertEqual(set(row), SCHEDULE_KEYS)

    def test_赛程项的字段取值(self):
        row = self.assertSuccess(self.client.get(SCHEDULES_URL))["results"][0]
        self.assertEqual(row["schedule_no"], self.first.schedule_no)
        self.assertEqual(row["event_id"], self.event.pk)
        self.assertEqual(row["event_name"], "2026 年校秋季田径运动会")
        self.assertEqual(row["item_id"], self.sprint.pk)
        self.assertEqual(row["item_name"], "男子 100 米")
        self.assertEqual(row["group_name"], "男子组")
        self.assertEqual(row["round"], "预赛")
        self.assertEqual(row["heat_no"], 1)
        self.assertEqual(row["round_label"], "预赛 第 1 组")
        self.assertEqual(row["start_time"], at(DAY).isoformat())
        self.assertEqual(row["end_time"], at(DAY, 9, 30).isoformat())
        self.assertEqual(row["venue"], "径赛跑道")
        self.assertEqual(row["judge"], self.judge.pk)
        self.assertEqual(row["judge_name"], "刘裁判")
        self.assertEqual(row["status"], "未开始")
        self.assertEqual(row["published"], 1)
        self.assertEqual(row["result_status"], "未录入")
        self.assertEqual(row["participant_count"], 6)
        self.assertEqual(row["entered_count"], 0)

    def test_已录人数只统计填过成绩的(self):
        self.first.results.filter(registration=self.approved[0]).update(
            score="11.5", entered_at=timezone.now()
        )
        rows = self.assertSuccess(self.client.get(SCHEDULES_URL))["results"]
        self.assertEqual((rows[0]["entered_count"], rows[0]["participant_count"]), (1, 6))

    def test_按赛事筛选(self):
        other_event = make_event(
            "另一场赛事", start=20, end=21, status="报名中", reg_start=-48, reg_deadline=48
        )
        other_item = make_item(other_event, "男子 100 米")
        make_schedule(other_item, at(20), self.judge, participants=self.approved[:1])
        data = self.assertSuccess(self.client.get(SCHEDULES_URL, {"event_id": self.event.pk}))
        self.assertEqual(ids(data), [self.first.pk, self.second.pk, self.third.pk])
        data = self.assertSuccess(self.client.get(SCHEDULES_URL, {"event_id": other_event.pk}))
        self.assertEqual(data["count"], 1)

    def test_按项目筛选(self):
        data = self.assertSuccess(self.client.get(SCHEDULES_URL, {"item_id": self.sprint.pk}))
        self.assertEqual(ids(data), [self.first.pk, self.second.pk, self.third.pk])

    def test_按比赛日筛选(self):
        first_day = days_from_today(DAY).isoformat()
        data = self.assertSuccess(self.client.get(SCHEDULES_URL, {"date": first_day}))
        self.assertEqual(ids(data), [self.first.pk, self.second.pk])
        data = self.assertSuccess(
            self.client.get(SCHEDULES_URL, {"date": days_from_today(DAY + 1).isoformat()})
        )
        self.assertEqual(ids(data), [self.third.pk])

    def test_筛选值为空串时按不筛选处理(self):
        data = self.assertSuccess(self.client.get(SCHEDULES_URL, {"event_id": "", "date": ""}))
        self.assertEqual(data["count"], 3)

    def test_非法筛选值返回400并指向该字段(self):
        for params in (
            {"event_id": "abc"},
            {"item_id": 0},
            {"date": "11-14"},
            {"scope": "mine"},
            {"result_status": "全部"},
        ):
            with self.subTest(params=params):
                self.assertFieldError(self.client.get(SCHEDULES_URL, params), next(iter(params)))

    def test_带着失效的Token也能访问(self):
        client = APIClient(HTTP_AUTHORIZATION="Bearer not-a-token")
        data = self.assertSuccess(client.get(SCHEDULES_URL))
        self.assertEqual(ids(data), [self.first.pk, self.second.pk, self.third.pk])

    def test_登录的运动员看到的也只是已发布的赛程(self):
        client = APIClient(HTTP_AUTHORIZATION=bearer(self.athletes[0]))
        data = self.assertSuccess(client.get(SCHEDULES_URL))
        self.assertEqual(data["count"], 3)

    def test_页码超出范围返回404(self):
        self.assertEnvelope(self.client.get(SCHEDULES_URL, {"page": 99}), 404)


class ScopeAllTest(QueryApiTest):
    """scope=all：连同未发布的赛程一起取，只有赛程编排权限可用"""

    def ids_with_scope(self, client):
        data = self.assertSuccess(client.get(SCHEDULES_URL, {"scope": "all"}))
        return ids(data)

    def test_管理员可以取到未发布的赛程(self):
        self.assertEqual(
            self.ids_with_scope(self.client),
            [self.first.pk, self.second.pk, self.hidden.pk, self.third.pk],
        )

    def test_管理员不加scope时也只看到已发布的(self):
        self.assertEqual(
            ids(self.assertSuccess(self.client.get(SCHEDULES_URL))),
            [self.first.pk, self.second.pk, self.third.pk],
        )

    def test_未登录不能取未发布的赛程(self):
        self.assertEnvelope(
            APIClient().get(SCHEDULES_URL, {"scope": "all"}), 401, message="请先登录"
        )

    def test_Token失效时按未登录处理(self):
        client = APIClient(HTTP_AUTHORIZATION="Bearer not-a-token")
        self.assertEnvelope(client.get(SCHEDULES_URL, {"scope": "all"}), 401, message="请先登录")

    def test_裁判与运动员不能取未发布的赛程(self):
        for user in (self.judge, self.athletes[0]):
            with self.subTest(role=user.role.code):
                client = APIClient(HTTP_AUTHORIZATION=bearer(user))
                self.assertEnvelope(client.get(SCHEDULES_URL, {"scope": "all"}), 403)

    def test_按成绩状态筛选(self):
        Schedule.objects.filter(pk=self.first.pk).update(result_status="待发布")
        Schedule.objects.filter(pk=self.hidden.pk).update(result_status="录入中")
        # 不加 scope 时在已发布的赛程里筛
        data = self.assertSuccess(self.client.get(SCHEDULES_URL, {"result_status": "待发布"}))
        self.assertEqual(ids(data), [self.first.pk])
        data = self.assertSuccess(
            self.client.get(SCHEDULES_URL, {"scope": "all", "result_status": "录入中"})
        )
        self.assertEqual(ids(data), [self.hidden.pk])
        data = self.assertSuccess(self.client.get(SCHEDULES_URL, {"result_status": "已撤回"}))
        self.assertEqual((data["count"], data["results"]), (0, []))


class OrderingTest(QueryApiTest):
    """三条赛程列表取页的 SQL 都要带 ORDER BY。

    赛程的查询集带聚合注解，模型的默认排序因此不再生效（Django 5.2 实测），返回顺序交给数据库：
    单独跑这个模块时恰好是开始时间的顺序，全量运行时执行计划变了才乱。所以除了比对返回顺序
    （见各列表的用例与 QueryApiTest 的数据集），还直接断言 SQL。
    """

    def page_sql(self, client, url):
        """这次请求里取赛程列表那一页的 SQL"""
        with CaptureQueriesContext(connection) as captured:
            self.assertSuccess(client.get(url))
        pages = [
            query["sql"]
            for query in captured.captured_queries
            if "sports_schedule" in query["sql"] and "LIMIT" in query["sql"]
        ]
        self.assertTrue(pages, "没有取到列表的 SQL")
        return pages

    def assertOrderedByStartTime(self, client, url):
        for sql in self.page_sql(client, url):
            self.assertIn("ORDER BY", sql)
            ordering = sql[sql.index("ORDER BY") :]
            self.assertTrue(ordering.startswith("ORDER BY `sports_schedule`.`start_time`"), sql)

    def test_公开列表的SQL按开始时间排序(self):
        self.assertOrderedByStartTime(APIClient(), SCHEDULES_URL)

    def test_我的赛程的SQL按开始时间排序(self):
        client = APIClient(HTTP_AUTHORIZATION=bearer(self.athletes[0]))
        self.assertOrderedByStartTime(client, MY_SCHEDULES_URL)

    def test_执裁赛程的SQL按开始时间排序(self):
        client = APIClient(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertOrderedByStartTime(client, JUDGE_SCHEDULES_URL)


class StatusTest(QueryApiTest):
    """比赛状态按时间推算，手动置为已结束的保持不变"""

    def status_of(self, schedule):
        rows = self.assertSuccess(APIClient().get(SCHEDULES_URL))["results"]
        return next(row["status"] for row in rows if row["id"] == schedule.pk)

    def test_还没到开始时间是未开始(self):
        self.assertEqual(self.status_of(self.first), "未开始")

    def test_开始之后预计结束之前是进行中(self):
        live = make_schedule(
            self.jump,
            timezone.now() - timedelta(minutes=10),
            self.judge,
            venue="田赛区",
            duration=30,
        )
        self.assertEqual(self.status_of(live), "进行中")

    def test_过了预计结束时间是已结束(self):
        over = make_schedule(
            self.jump,
            timezone.now() - timedelta(minutes=60),
            self.judge,
            venue="田赛区",
            duration=30,
        )
        self.assertEqual(self.status_of(over), "已结束")

    def test_手动置为已结束后即使没到开始时间也是已结束(self):
        finished = make_schedule(
            self.jump, at(DAY, 16), self.judge, venue="田赛区", status="已结束", duration=30
        )
        self.assertEqual(self.status_of(finished), "已结束")


class MyScheduleTest(QueryApiTest):
    """以 athlete01 的身份调用：他参加 first、second（已发布）与 hidden（未发布）"""

    def setUp(self):
        super().setUp()
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[0]))

    def test_只返回本人参加的已发布赛程(self):
        data = self.assertSuccess(self.client.get(MY_SCHEDULES_URL))
        self.assertEqual(ids(data), [self.first.pk, self.second.pk])

    def test_别的运动员参加的赛程不在(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[4]))
        data = self.assertSuccess(self.client.get(MY_SCHEDULES_URL))
        self.assertEqual(ids(data), [self.first.pk])

    def test_没有参赛的运动员得到空列表(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[7]))
        data = self.assertSuccess(self.client.get(MY_SCHEDULES_URL))
        self.assertEqual((data["count"], data["results"]), (0, []))

    def test_按赛事筛选(self):
        other_event = make_event(
            "另一场赛事", start=20, end=21, status="报名中", reg_start=-48, reg_deadline=48
        )
        make_schedule(
            make_item(other_event, "男子 100 米"),
            at(20),
            self.judge,
            participants=self.approved[:1],
        )
        data = self.assertSuccess(self.client.get(MY_SCHEDULES_URL, {"event_id": other_event.pk}))
        self.assertEqual(data["count"], 1)
        data = self.assertSuccess(self.client.get(MY_SCHEDULES_URL, {"event_id": self.event.pk}))
        self.assertEqual(ids(data), [self.first.pk, self.second.pk])

    def test_未登录不能查看(self):
        self.assertEnvelope(APIClient().get(MY_SCHEDULES_URL), 401, message="请先登录")

    def test_裁判默认不能查看我的赛程(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.client.get(MY_SCHEDULES_URL), 403)

    def test_权限被收回后下一次请求即被拒绝(self):
        role = Role.objects.get(code="athlete")
        permission = Permission.objects.get(code="schedule.query_mine")
        role.permissions.remove(permission)
        self.assertEnvelope(self.client.get(MY_SCHEDULES_URL), 403)


class JudgeScheduleTest(QueryApiTest):
    """以 judge01 的身份调用：他执裁 first、third（已发布）与 hidden（未发布）"""

    def setUp(self):
        super().setUp()
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))

    def test_只返回本人执裁的已发布赛程(self):
        data = self.assertSuccess(self.client.get(JUDGE_SCHEDULES_URL))
        self.assertEqual(ids(data), [self.first.pk, self.third.pk])

    def test_按比赛日筛选(self):
        data = self.assertSuccess(
            self.client.get(JUDGE_SCHEDULES_URL, {"date": days_from_today(DAY).isoformat()})
        )
        self.assertEqual(ids(data), [self.first.pk])

    def test_未登录不能查看(self):
        self.assertEnvelope(APIClient().get(JUDGE_SCHEDULES_URL), 401, message="请先登录")

    def test_运动员默认不能查看执裁赛程(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[0]))
        self.assertEnvelope(self.client.get(JUDGE_SCHEDULES_URL), 403)
