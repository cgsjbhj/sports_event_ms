"""编排进度：ScheduleService.progress_of 与 GET /events/{id}?with_progress=1。

后台「待编排项目」队列据它显示每个项目已编排的预赛组数、还没排的人数、能否编排决赛（F-12）。
"""

from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import bearer, make_athlete
from apps.events.models import EventItem
from apps.events.tests.helpers import detail_url as event_detail_url
from apps.events.tests.helpers import make_item, make_registration
from apps.schedules.models import Schedule
from apps.schedules.services import ScheduleService
from apps.schedules.tests.helpers import (
    APPROVED,
    SCHEDULES_URL,
    ScheduleApiTest,
    arrange_payload,
    at,
    make_schedule,
)

DAY = 10
PROGRESS_KEYS = {
    "approved_count",
    "prelim_heat_count",
    "prelim_pending_count",
    "prelim_submitted",
    "final_candidate_count",
    "final_arranged",
}


class ProgressTest(ScheduleApiTest):
    """self.client 以管理员身份调用。

    在 ScheduleApiTest 的数据集上（100 米有 6 条已通过的报名，另各有一条待审核、已驳回的；
    跳远没有报名）另有：

    - 100 米 预赛 第 1 组：运动员01 至 04 共 4 人参加，成绩已提交（待发布）。
      运动员01 11.5、运动员02 11.2，运动员03 弃权，运动员04 没有录成绩
    - 接力（现造的项目，没有预赛）：3 条已通过的报名；决赛已编排，前 2 人参加
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.relay = make_item(cls.event, "男子 4×100 米接力", max_entries=50)
        relay_entries = [
            make_registration(
                make_athlete(f"runner{index:02d}", student_no=f"2030{index:04d}"),
                cls.relay,
                status=APPROVED,
                reviewer=cls.admin,
            )
            for index in (1, 2, 3)
        ]
        cls.heat = make_schedule(cls.sprint, at(DAY), cls.judge, participants=cls.approved[:4])
        for registration, (score, remark) in (
            (cls.approved[0], ("11.5", "正常")),
            (cls.approved[1], ("11.2", "正常")),
            (cls.approved[2], (None, "弃权")),
        ):
            cls.heat.results.filter(registration=registration).update(
                score=score, remark=remark, entered_at=timezone.now()
            )
        Schedule.objects.filter(pk=cls.heat.pk).update(result_status="待发布")
        cls.final = make_schedule(
            cls.relay,
            at(DAY, 15),
            cls.judge,
            round="决赛",
            heat_no=0,
            venue="第二跑道",
            participants=relay_entries[:2],
        )
        cls.expected = {
            cls.sprint.pk: {
                "approved_count": 6,
                "prelim_heat_count": 1,
                "prelim_pending_count": 2,
                "prelim_submitted": True,
                "final_candidate_count": 2,
                "final_arranged": False,
            },
            cls.jump.pk: {
                "approved_count": 0,
                "prelim_heat_count": 0,
                "prelim_pending_count": 0,
                "prelim_submitted": True,
                "final_candidate_count": 0,
                "final_arranged": False,
            },
            cls.relay.pk: {
                "approved_count": 3,
                "prelim_heat_count": 0,
                "prelim_pending_count": 3,
                "prelim_submitted": True,
                "final_candidate_count": 1,
                "final_arranged": True,
            },
        }

    def progress_of(self):
        return ScheduleService.progress_of(EventItem.objects.filter(event=self.event))


class ProgressServiceTest(ProgressTest):
    def test_各项进度的取值(self):
        self.assertEqual(self.progress_of(), self.expected)

    def test_只算审核通过的报名(self):
        # 100 米另有 1 条待审核、1 条已驳回的报名
        self.assertEqual(self.progress_of()[self.sprint.pk]["approved_count"], 6)

    def test_弃权与没录成绩的不算决赛候选(self):
        self.assertEqual(
            self.progress_of()[self.sprint.pk]["final_candidate_count"],
            2,
            "4 人参加预赛：运动员03 弃权、运动员04 没有录成绩",
        )

    def test_没有预赛的项目决赛候选是全部已通过的报名(self):
        # 接力已排进决赛的 2 人不再算
        self.assertEqual(self.progress_of()[self.relay.pk]["final_candidate_count"], 1)

    def test_预赛成绩没提交时不能编排决赛(self):
        Schedule.objects.filter(pk=self.heat.pk).update(result_status="录入中")
        progress = self.progress_of()[self.sprint.pk]
        self.assertEqual(
            (progress["prelim_submitted"], progress["final_candidate_count"]), (False, None)
        )

    def test_决赛编排后没有剩余候选(self):
        make_schedule(
            self.sprint,
            at(DAY, 16),
            self.judge,
            round="决赛",
            heat_no=0,
            venue="第二跑道",
            participants=self.approved[:2],
        )
        progress = self.progress_of()[self.sprint.pk]
        self.assertEqual((progress["final_candidate_count"], progress["final_arranged"]), (0, True))

    def test_与候选名单的口径一致(self):
        """正对照：待排人数、决赛候选人数与 candidates 给出的名单长度相同"""
        progress = self.progress_of()
        for item in (self.sprint, self.jump, self.relay):
            with self.subTest(item=item.name):
                self.assertEqual(
                    progress[item.pk]["prelim_pending_count"],
                    len(ScheduleService.candidates(item, Schedule.Round.PRELIM)),
                )
                if progress[item.pk]["prelim_submitted"]:
                    self.assertEqual(
                        progress[item.pk]["final_candidate_count"],
                        len(ScheduleService.candidates(item, Schedule.Round.FINAL)),
                    )
                else:
                    self.assertIsNone(progress[item.pk]["final_candidate_count"])

    def test_不论多少个项目都只查5次数据库(self):
        items = list(EventItem.objects.filter(event=self.event))
        self.assertEqual(len(items), 3)
        with self.assertNumQueries(5):
            ScheduleService.progress_of(items)

    def test_没有项目时返回空字典(self):
        self.assertEqual(ScheduleService.progress_of([]), {})


class ProgressApiTest(ProgressTest):
    """GET /events/{id}?with_progress=1：带赛事维护或赛程编排权限的请求才得到编排进度"""

    def detail(self, client=None, **params):
        return (client or self.client).get(event_detail_url(self.event), params)

    def sprint_progress(self, data):
        return next(item["progress"] for item in data["items"] if item["id"] == self.sprint.pk)

    def test_带with_progress时每个比赛项目带进度(self):
        data = self.assertSuccess(self.detail(with_progress="1"))
        self.assertEqual({item["id"]: item["progress"] for item in data["items"]}, self.expected)
        for item in data["items"]:
            self.assertEqual(set(item["progress"]), PROGRESS_KEYS)

    def test_进度不改变项目的其他字段(self):
        plain = {item["id"]: item for item in self.assertSuccess(self.detail())["items"]}
        for item in plain.values():
            self.assertNotIn("progress", item, "不带 with_progress 时项目里没有进度")
        for item in self.assertSuccess(self.detail(with_progress="1"))["items"]:
            progress = item.pop("progress")
            self.assertEqual(item, plain[item["id"]])
            self.assertEqual(progress, self.expected[item["id"]])

    def test_with_progress为0时不带进度(self):
        for item in self.assertSuccess(self.detail(with_progress="0"))["items"]:
            self.assertNotIn("progress", item)

    def test_编排后进度随之变化(self):
        before = self.sprint_progress(self.assertSuccess(self.detail(with_progress="1")))
        self.assertEqual((before["prelim_heat_count"], before["prelim_pending_count"]), (1, 2))
        # 把剩下的运动员05、06 排进第 2 组
        response = self.client.post(
            SCHEDULES_URL, arrange_payload(self.sprint, self.judge2, at(DAY, 11))
        )
        self.assertSuccess(response, 201)
        after = self.sprint_progress(self.assertSuccess(self.detail(with_progress="1")))
        self.assertEqual((after["prelim_heat_count"], after["prelim_pending_count"]), (2, 0))

    def test_未登录不能取编排进度(self):
        response = APIClient().get(event_detail_url(self.event), {"with_progress": "1"})
        self.assertEnvelope(response, 401, message="请先登录")

    def test_Token失效时按未登录处理(self):
        client = APIClient(HTTP_AUTHORIZATION="Bearer not-a-token")
        url = event_detail_url(self.event)
        self.assertEnvelope(client.get(url, {"with_progress": "1"}), 401, message="请先登录")
        # 不取进度时照常可以浏览
        self.assertSuccess(client.get(url))

    def test_运动员与裁判默认不能取编排进度(self):
        url = event_detail_url(self.event)
        for user in (self.athletes[0], self.judge):
            with self.subTest(role=user.role.code):
                client = APIClient(HTTP_AUTHORIZATION=bearer(user))
                self.assertEnvelope(client.get(url, {"with_progress": "1"}), 403)
                self.assertSuccess(client.get(url))

    def test_被授予赛程编排权限的裁判可以取进度(self):
        Role.objects.get(code="judge").permissions.add(
            Permission.objects.get(code="schedule.arrange")
        )
        client = APIClient(HTTP_AUTHORIZATION=bearer(self.judge))
        data = self.assertSuccess(self.detail(client, with_progress="1"))
        self.assertEqual({item["id"]: item["progress"] for item in data["items"]}, self.expected)
