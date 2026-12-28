"""F-17 成绩发布与撤回（需要 result.publish）、F-18 成绩查询：
PATCH /schedules/{id}/results/publish、PATCH /schedules/{id}/results/revoke、
GET /results（公开）、GET /results/my（本人）。规则 R-09、R-10。
"""

from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import bearer, make_athlete
from apps.events.tests.helpers import make_event, make_item, make_registration
from apps.results.serializers import format_score
from apps.results.services import ResultService
from apps.schedules.models import Schedule
from apps.schedules.tests.helpers import (
    APPROVED,
    SCHEDULES_URL,
    ScheduleApiTest,
    at,
    make_schedule,
)

DAY = 10
RESULTS_URL = "/api/v1/results"
MY_RESULTS_URL = "/api/v1/results/my"
PUBLIC_KEYS = {
    "rank",
    "points",
    "score",
    "remark",
    "name",
    "unit",
    "schedule_id",
    "schedule_no",
    "round",
    "heat_no",
    "round_label",
    "start_time",
    "venue",
    "judge_name",
    "event_id",
    "event_name",
    "item_id",
    "item_name",
    "group_name",
    "score_unit",
    "rank_rule_label",
}


def action_url(schedule, action):
    return f"{SCHEDULES_URL}/{schedule.pk}/results/{action}"


def submit(schedule, scores):
    """给一场赛程填上成绩、排名并置为「待发布」，相当于裁判提交。scores 是 {报名: 成绩}"""
    for registration, score in scores.items():
        schedule.results.filter(registration=registration).update(
            score=score, entered_at=timezone.now()
        )
    ResultService.rank(schedule)
    Schedule.objects.filter(pk=schedule.pk).update(result_status=Schedule.ResultStatus.PENDING)


class PublishApiTest(ScheduleApiTest):
    """在 ScheduleApiTest 的数据集上另有 4 场赛程：

    - race_a：100 米，第 1 个比赛日 09:00，已发布，成绩待发布；4 人参加，3 人有成绩
    - race_b：跳远，第 1 个比赛日 14:00，已发布，成绩待发布；2 人参加，都有成绩
    - race_c：100 米，第 2 个比赛日 09:00，已发布，成绩还在录入中
    - race_d：100 米，第 1 个比赛日 15:00，赛程未发布，成绩已发布
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.race_a = make_schedule(cls.sprint, at(DAY), cls.judge, participants=cls.approved[:4])
        submit(
            cls.race_a,
            {cls.approved[0]: "11.5", cls.approved[1]: "11.2", cls.approved[2]: "13.0"},
        )
        cls.race_b = make_schedule(
            cls.jump, at(DAY, 14), cls.judge2, venue="田赛区", participants=cls.approved[4:6]
        )
        submit(cls.race_b, {cls.approved[4]: "6.10", cls.approved[5]: "7.25"})
        cls.race_c = make_schedule(
            cls.sprint,
            at(DAY + 1),
            cls.judge,
            participants=cls.approved[:2],
            result_status="录入中",
        )
        cls.race_c.results.filter(registration=cls.approved[0]).update(
            score="11.9", entered_at=timezone.now()
        )
        cls.race_d = make_schedule(
            cls.sprint,
            at(DAY, 15),
            cls.judge,
            published=0,
            result_status="已发布",
            participants=cls.approved[:1],
        )
        cls.race_d.results.update(score="11.1")


class PublishTest(PublishApiTest):
    def test_发布后成绩状态为已发布(self):
        data = self.assertSuccess(self.client.patch(action_url(self.race_a, "publish"), {}))
        self.assertEqual(data["result_status"], "已发布")
        self.assertEqual(data["id"], self.race_a.pk)
        self.race_a.refresh_from_db()
        self.assertEqual(self.race_a.result_status, "已发布")

    def test_只有待发布的成绩才能发布(self):
        for schedule, status in (
            (self.race_c, "录入中"),
            (self.race_d, "已发布"),
            (self.make_with("未录入"), "未录入"),
            (self.make_with("已撤回"), "已撤回"),
        ):
            with self.subTest(status=status):
                body = self.assertEnvelope(
                    self.client.patch(action_url(schedule, "publish"), {}), 409
                )
                self.assertEqual(body["data"]["reason"], "只有待发布的成绩才能发布")
                self.assertEqual(body["data"]["schedule_id"], schedule.pk)

    def make_with(self, status):
        return make_schedule(
            self.sprint, at(DAY, 16), self.judge2, venue="第二跑道", result_status=status
        )

    def test_撤回后成绩状态为已撤回且名次清空(self):
        self.client.patch(action_url(self.race_a, "publish"), {})
        data = self.assertSuccess(self.client.patch(action_url(self.race_a, "revoke"), {}))
        self.assertEqual(data["result_status"], "已撤回")
        rows = list(self.race_a.results.all())
        self.assertEqual({(row.rank, row.points) for row in rows}, {(None, 0)}, "名次与得分应清空")
        self.assertCountEqual(
            [format_score(row.score) for row in rows],
            ["11.5", "11.2", "13", None],
            "成绩保留给裁判修改",
        )

    def test_只有已发布的成绩才能撤回(self):
        for schedule, status in (
            (self.race_a, "待发布"),
            (self.race_c, "录入中"),
            (self.make_with("未录入"), "未录入"),
            (self.make_with("已撤回"), "已撤回"),
        ):
            with self.subTest(status=status):
                body = self.assertEnvelope(
                    self.client.patch(action_url(schedule, "revoke"), {}), 409
                )
                self.assertEqual(body["data"]["reason"], "只有已发布的成绩才能撤回")

    def test_撤回后重新提交还能再发布(self):
        self.client.patch(action_url(self.race_a, "publish"), {})
        self.client.patch(action_url(self.race_a, "revoke"), {})
        # 裁判重新提交
        submit(
            self.race_a,
            {self.approved[0]: "11.4", self.approved[1]: "11.2", self.approved[2]: "13.0"},
        )
        data = self.assertSuccess(self.client.patch(action_url(self.race_a, "publish"), {}))
        self.assertEqual(data["result_status"], "已发布")

    def test_发布不存在的赛程返回404(self):
        self.assertEnvelope(self.client.patch(f"{SCHEDULES_URL}/999999/results/publish", {}), 404)
        self.assertEnvelope(self.client.patch(f"{SCHEDULES_URL}/999999/results/revoke", {}), 404)

    def test_未登录不能发布或撤回(self):
        self.assertEnvelope(
            APIClient().patch(action_url(self.race_a, "publish"), {}), 401, message="请先登录"
        )
        self.assertEnvelope(
            APIClient().patch(action_url(self.race_a, "revoke"), {}), 401, message="请先登录"
        )

    def test_裁判与运动员默认不能发布或撤回(self):
        for user in (self.judge, self.athletes[0]):
            for action in ("publish", "revoke"):
                with self.subTest(role=user.role.code, action=action):
                    self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
                    self.assertEnvelope(self.client.patch(action_url(self.race_a, action), {}), 403)
        self.race_a.refresh_from_db()
        self.assertEqual(self.race_a.result_status, "待发布")

    def test_被授予成绩发布权限的裁判可以发布(self):
        Role.objects.get(code="judge").permissions.add(
            Permission.objects.get(code="result.publish")
        )
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        data = self.assertSuccess(self.client.patch(action_url(self.race_a, "publish"), {}))
        self.assertEqual(data["result_status"], "已发布")


class PublicResultTest(PublishApiTest):
    """race_a 与 race_b 的成绩已发布"""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for schedule in (cls.race_a, cls.race_b):
            Schedule.objects.filter(pk=schedule.pk).update(
                result_status=Schedule.ResultStatus.PUBLISHED
            )

    def setUp(self):
        super().setUp()
        self.client = APIClient()

    def test_只返回赛程与成绩都已发布的记录(self):
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"page_size": 100}))
        self.assertEqual(
            [row["schedule_id"] for row in data["results"]],
            [self.race_a.pk] * 3 + [self.race_b.pk] * 2,
        )
        self.assertEqual(data["count"], 5)

    def test_同一场里按名次排列_不同场按比赛时间排列(self):
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"page_size": 100}))
        ranks = [(row["schedule_no"], row["rank"]) for row in data["results"]]
        self.assertEqual(
            ranks,
            [
                (self.race_a.schedule_no, 1),
                (self.race_a.schedule_no, 2),
                (self.race_a.schedule_no, 3),
                (self.race_b.schedule_no, 1),
                (self.race_b.schedule_no, 2),
            ],
        )

    def test_没有名次的排在同一场的最后(self):
        # 把第三名的备注改成犯规后重新排名、发布：他没有名次，应排在同一场的最后
        self.race_a.results.filter(registration=self.approved[2]).update(remark="犯规")
        ResultService.rank(self.race_a)
        Schedule.objects.filter(pk=self.race_a.pk).update(result_status="已发布")
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"page_size": 100}))
        rows = [row for row in data["results"] if row["schedule_id"] == self.race_a.pk]
        self.assertEqual([row["remark"] for row in rows], ["正常", "正常", "犯规"])
        self.assertEqual([row["rank"] for row in rows], [1, 2, None])

    def test_成绩行不含学号与报名编号(self):
        for row in self.assertSuccess(self.client.get(RESULTS_URL, {"page_size": 100}))["results"]:
            self.assertEqual(set(row), PUBLIC_KEYS)
            self.assertNotIn("student_no", row)
            self.assertNotIn("registration_id", row)

    def test_成绩行的字段取值(self):
        row = self.assertSuccess(self.client.get(RESULTS_URL, {"page_size": 100}))["results"][0]
        self.assertEqual(row["rank"], 1)
        self.assertEqual(row["points"], 9)
        self.assertEqual(row["score"], "11.2")
        self.assertEqual(row["remark"], "正常")
        self.assertEqual(row["name"], "运动员02")
        self.assertEqual(row["unit"], "信息工程学院")
        self.assertEqual(row["schedule_no"], self.race_a.schedule_no)
        self.assertEqual(row["round_label"], "预赛 第 1 组")
        self.assertEqual(row["judge_name"], "刘裁判")
        self.assertEqual(row["event_name"], "2026 年校秋季田径运动会")
        self.assertEqual(row["item_name"], "男子 100 米")
        self.assertEqual(row["group_name"], "男子组")
        self.assertEqual(row["score_unit"], "秒")
        self.assertEqual(row["rank_rule_label"], "用时短者名次在前")

    def test_按赛事筛选(self):
        other_event = make_event(
            "另一场赛事", start=20, end=21, status="报名中", reg_start=-48, reg_deadline=48
        )
        other_item = make_item(other_event, "男子 100 米")
        registration = make_registration(
            make_athlete("other01", student_no="20400001"),
            other_item,
            status=APPROVED,
            reviewer=self.admin,
        )
        other = make_schedule(
            other_item,
            at(20),
            self.judge,
            result_status="已发布",
            participants=[registration],
        )
        other.results.update(score="10.9", rank=1, points=9)
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"event_id": other_event.pk}))
        self.assertEqual([row["schedule_id"] for row in data["results"]], [other.pk])
        data = self.assertSuccess(
            self.client.get(RESULTS_URL, {"event_id": self.event.pk, "page_size": 100})
        )
        self.assertEqual(data["count"], 5)

    def test_按项目与轮次筛选(self):
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"item_id": self.jump.pk}))
        self.assertEqual(
            [row["schedule_id"] for row in data["results"]], [self.race_b.pk, self.race_b.pk]
        )
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"item_id": self.sprint.pk}))
        self.assertEqual({row["schedule_id"] for row in data["results"]}, {self.race_a.pk})

    def test_筛选值为空串时按不筛选处理(self):
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"event_id": "", "round": ""}))
        self.assertEqual(data["count"], 5)

    def test_非法筛选值返回400并指向该字段(self):
        for params in ({"event_id": "abc"}, {"item_id": 0}, {"round": "半决赛"}):
            with self.subTest(params=params):
                self.assertFieldError(self.client.get(RESULTS_URL, params), next(iter(params)))

    def test_带着失效的Token也能访问(self):
        client = APIClient(HTTP_AUTHORIZATION="Bearer not-a-token")
        self.assertEqual(self.assertSuccess(client.get(RESULTS_URL))["count"], 5)

    def test_page_size改变每页条数且翻页链接保留它(self):
        data = self.assertSuccess(self.client.get(RESULTS_URL, {"page_size": 2}))
        self.assertEqual(len(data["results"]), 2)
        self.assertEqual(data["next"], f"{RESULTS_URL}?page=2&page_size=2")


class MyResultTest(PublishApiTest):
    """以 athlete01 的身份调用。

    他的成绩：race_a 第 2 名（已发布）、race_c 还在录入中、race_d 的赛程未发布。
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Schedule.objects.filter(pk=cls.race_a.pk).update(
            result_status=Schedule.ResultStatus.PUBLISHED
        )

    def setUp(self):
        super().setUp()
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[0]))

    def test_只返回本人已发布的成绩(self):
        data = self.assertSuccess(self.client.get(MY_RESULTS_URL))
        self.assertEqual([row["schedule_id"] for row in data["results"]], [self.race_a.pk])
        row = data["results"][0]
        self.assertEqual((row["name"], row["rank"], row["score"]), ("运动员01", 2, "11.5"))
        self.assertEqual(row["registration_id"], self.approved[0].pk, "本人的成绩带报名编号")

    def test_没有成绩的运动员得到空列表(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[7]))
        data = self.assertSuccess(self.client.get(MY_RESULTS_URL))
        self.assertEqual((data["count"], data["results"]), (0, []))

    def test_未登录不能查看(self):
        self.assertEnvelope(APIClient().get(MY_RESULTS_URL), 401, message="请先登录")

    def test_裁判默认不能查看我的成绩(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.client.get(MY_RESULTS_URL), 403)

    def test_权限被收回后下一次请求即被拒绝(self):
        role = Role.objects.get(code="athlete")
        role.permissions.remove(Permission.objects.get(code="result.query_mine"))
        self.assertEnvelope(self.client.get(MY_RESULTS_URL), 403)
