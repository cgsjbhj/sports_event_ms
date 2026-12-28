"""F-15、F-16 成绩录入与自动排名（裁判身份，需要 result.enter）：
GET 与 POST /api/v1/schedules/{id}/results。规则 R-07（排名）、R-08（得分）。
"""

from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.helpers import bearer, make_athlete
from apps.events.tests.helpers import make_registration
from apps.registrations.models import Registration
from apps.results.models import Result
from apps.schedules.models import Schedule
from apps.schedules.tests.helpers import (
    APPROVED,
    ScheduleApiTest,
    at,
    make_schedule,
    results_url,
)

SHEET_ROW_KEYS = {
    "registration_id",
    "reg_no",
    "name",
    "student_no",
    "unit",
    "score",
    "remark",
    "rank",
    "points",
    "entered_at",
}
NOT_FINISHED = "比赛尚未结束，不能录入成绩"
PUBLISHED = "成绩已发布，需要更正时先由管理员撤回"


def row(registration, score=None, remark="正常"):
    """录入表里的一行"""
    return {"registration_id": registration.pk, "score": score, "remark": remark}


def table_of(data):
    """响应里的录入表：{报名编号: (成绩, 名次, 得分, 备注)}"""
    return {
        item["registration_id"]: (item["score"], item["rank"], item["points"], item["remark"])
        for item in data["results"]
    }


class EntryTest(ScheduleApiTest):
    """self.client 以 judge01 的身份调用。

    在 ScheduleApiTest 的数据集上另有一场已结束的预赛 race：60 分钟前开始、时长 30 分钟，6 人参加。
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.race = make_schedule(
            cls.sprint,
            timezone.now() - timedelta(minutes=60),
            cls.judge,
            duration=30,
            participants=cls.approved,
        )

    def setUp(self):
        super().setUp()
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))

    def enter(self, results, submit=True, schedule=None):
        return self.client.post(
            results_url(schedule or self.race), {"submit": submit, "results": results}
        )

    def more_athletes(self, count, item):
        """现造 count 名运动员与等量的已通过报名"""
        base = Registration.objects.count()
        return [
            make_registration(
                make_athlete(f"runner{base + index:03d}", student_no=f"2031{base + index:04d}"),
                item,
                status=APPROVED,
                reviewer=self.admin,
            )
            for index in range(count)
        ]

    def assertRejected(self, response, schedule, reason):
        body = self.assertEnvelope(response, 409)
        self.assertEqual(body["data"]["reason"], reason)
        self.assertEqual(body["data"]["schedule_id"], schedule.pk)
        self.assertEqual(
            Result.objects.exclude(entered_at=None).count(), 0, "被拒绝的录入不应改动任何成绩"
        )
        return body

    # ---- 录入表 ----

    def test_录入表带赛程信息与参赛名单(self):
        data = self.assertSuccess(self.client.get(results_url(self.race)))
        self.assertEqual(data["schedule_no"], self.race.schedule_no)
        self.assertEqual(data["status"], "已结束")
        self.assertEqual(data["result_status"], "未录入")
        self.assertEqual(data["rank_rule"], "asc")
        self.assertEqual(data["rank_rule_label"], "用时短者名次在前")
        self.assertEqual(data["score_unit"], "秒")
        self.assertEqual(data["participant_count"], 6)
        self.assertEqual(data["entered_count"], 0)
        self.assertEqual(
            [item["registration_id"] for item in data["results"]],
            [registration.pk for registration in self.approved],
        )

    def test_录入表里的运动员带报名信息(self):
        first = self.assertSuccess(self.client.get(results_url(self.race)))["results"][0]
        self.assertEqual(set(first), SHEET_ROW_KEYS)
        self.assertEqual(first["name"], "运动员01")
        self.assertEqual(first["reg_no"], self.approved[0].reg_no)
        self.assertEqual(first["student_no"], "20230001")
        self.assertEqual(first["unit"], "信息工程学院")
        self.assertEqual((first["score"], first["rank"], first["points"]), (None, None, 0))
        self.assertEqual((first["remark"], first["entered_at"]), ("正常", None))

    # ---- 保存与提交 ----

    def test_提交成绩后自动排名并置为待发布(self):
        response = self.enter(
            [
                row(self.approved[0], "12.5"),
                row(self.approved[1], "11.2"),
                row(self.approved[2], "13.0"),
            ]
        )
        data = self.assertSuccess(response)
        self.assertEqual(data["result_status"], "待发布")
        self.assertEqual(data["entered_count"], 3)
        table = table_of(data)
        self.assertEqual(table[self.approved[1].pk], ("11.2", 1, 9, "正常"))
        self.assertEqual(table[self.approved[0].pk], ("12.5", 2, 7, "正常"))
        self.assertEqual(table[self.approved[2].pk], ("13", 3, 6, "正常"))
        self.assertEqual(table[self.approved[3].pk], (None, None, 0, "正常"), "没录入的不参与排名")
        self.race.refresh_from_db()
        self.assertEqual(self.race.result_status, "待发布")

    def test_保存只是暂存不排名(self):
        data = self.assertSuccess(self.enter([row(self.approved[0], "12.5")], submit=False))
        self.assertEqual(data["result_status"], "录入中")
        self.assertEqual(data["entered_count"], 1)
        self.assertEqual(table_of(data)[self.approved[0].pk][1:3], (None, 0))
        self.race.refresh_from_db()
        self.assertEqual(self.race.result_status, "录入中")

    def test_保存后提交时一并排名(self):
        self.assertSuccess(self.enter([row(self.approved[0], "12.5")], submit=False))
        data = self.assertSuccess(self.enter([row(self.approved[1], "11.2")]))
        table = table_of(data)
        self.assertEqual(data["result_status"], "待发布")
        self.assertEqual(table[self.approved[1].pk][1], 1)
        self.assertEqual(table[self.approved[0].pk][1], 2, "之前保存的成绩也在排名之列")

    def test_田赛按成绩降序排名(self):
        race = make_schedule(
            self.jump, past(), self.judge, venue="田赛区", participants=self.approved
        )
        data = self.assertSuccess(
            self.enter(
                [row(self.approved[0], "6.10"), row(self.approved[1], "7.25")], schedule=race
            )
        )
        table = table_of(data)
        self.assertEqual(table[self.approved[1].pk][1], 1)
        self.assertEqual(table[self.approved[0].pk][1], 2)
        self.assertEqual(data["rank_rule_label"], "成绩大者名次在前")

    def test_前八名依次记分其余为零(self):
        runners = self.approved + self.more_athletes(4, self.sprint)
        race = make_schedule(self.sprint, past(), self.judge, duration=30, participants=runners)
        data = self.assertSuccess(
            self.enter(
                [row(registration, str(10 + index)) for index, registration in enumerate(runners)],
                schedule=race,
            )
        )
        table = table_of(data)
        self.assertEqual([table[r.pk][1] for r in runners], list(range(1, 11)))
        self.assertEqual([table[r.pk][2] for r in runners], [9, 7, 6, 5, 4, 3, 2, 1, 0, 0])

    def test_并列时名次相同后面的名次顺延且取较高的分(self):
        data = self.assertSuccess(
            self.enter(
                [
                    row(self.approved[0], "11.5"),
                    row(self.approved[1], "11.5"),
                    row(self.approved[2], "11.6"),
                ]
            )
        )
        table = table_of(data)
        self.assertEqual(table[self.approved[0].pk][1:3], (1, 9))
        self.assertEqual(table[self.approved[1].pk][1:3], (1, 9))
        self.assertEqual(table[self.approved[2].pk][1:3], (3, 6), "两人并列第 1，下一人是第 3")

    def test_弃权与犯规不参与排名(self):
        data = self.assertSuccess(
            self.enter(
                [
                    row(self.approved[0], "12.0"),
                    row(self.approved[1], None, "弃权"),
                    row(self.approved[2], None, "犯规"),
                ]
            )
        )
        table = table_of(data)
        self.assertEqual(table[self.approved[0].pk][1:3], (1, 9))
        self.assertEqual(table[self.approved[1].pk][1:3], (None, 0))
        self.assertEqual(table[self.approved[2].pk][1:3], (None, 0))
        self.assertEqual(
            (table[self.approved[1].pk][3], table[self.approved[2].pk][3]), ("弃权", "犯规")
        )

    def test_提交后可以再次提交以更正(self):
        self.assertSuccess(self.enter([row(self.approved[0], "12.5")]))
        data = self.assertSuccess(self.enter([row(self.approved[0], "11.9")]))
        self.assertEqual(table_of(data)[self.approved[0].pk][:3], ("11.9", 1, 9))

    def test_撤回后裁判可以重新录入(self):
        Result.objects.filter(schedule=self.race).update(score="12.0", entered_at=timezone.now())
        Schedule.objects.filter(pk=self.race.pk).update(result_status="已撤回")
        data = self.assertSuccess(self.enter([row(self.approved[0], "11.0")]))
        self.assertEqual(data["result_status"], "待发布")
        self.assertEqual(table_of(data)[self.approved[0].pk][:3], ("11", 1, 9))

    def test_成绩已发布后不能再录入(self):
        Schedule.objects.filter(pk=self.race.pk).update(result_status="已发布")
        self.assertRejected(self.enter([row(self.approved[0], "12.5")]), self.race, PUBLISHED)

    # ---- 什么时候能录 ----

    def test_比赛还没开始不能录入(self):
        upcoming = make_schedule(self.sprint, at(10), self.judge, participants=self.approved)
        self.assertRejected(
            self.enter([row(self.approved[0], "12.5")], schedule=upcoming), upcoming, NOT_FINISHED
        )

    def test_比赛进行中也不能录入(self):
        live = make_schedule(
            self.sprint,
            timezone.now() - timedelta(minutes=5),
            self.judge,
            duration=30,
            participants=self.approved,
        )
        self.assertRejected(
            self.enter([row(self.approved[0], "12.5")], schedule=live), live, NOT_FINISHED
        )

    def test_手动结束后没到时间也可以录入(self):
        finished = make_schedule(
            self.sprint, at(10), self.judge, status="已结束", participants=self.approved
        )
        self.assertSuccess(self.enter([row(self.approved[0], "12.5")], schedule=finished))

    # ---- 谁能录 ----

    def test_不是本场裁判不能录入也不能查看录入表(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge2))
        self.assertEnvelope(self.client.get(results_url(self.race)), 403)
        self.assertEnvelope(self.enter([row(self.approved[0], "12.5")]), 403)
        self.assertEqual(Result.objects.exclude(entered_at=None).count(), 0)

    def test_运动员不能查看或录入(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[0]))
        self.assertEnvelope(self.client.get(results_url(self.race)), 403)
        self.assertEnvelope(self.enter([row(self.approved[0], "12.5")]), 403)

    def test_管理员可以查看录入表但不能替裁判录入(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        self.assertSuccess(self.client.get(results_url(self.race)))
        self.assertEnvelope(self.enter([row(self.approved[0], "12.5")]), 403)
        self.assertEqual(Result.objects.exclude(entered_at=None).count(), 0)

    def test_未登录不能查看(self):
        self.assertEnvelope(APIClient().get(results_url(self.race)), 401, message="请先登录")

    # ---- 入参校验 ----

    def test_提交时没有任何成绩则400(self):
        self.assertFieldError(self.enter([row(self.approved[0])]), "results")

    def test_报名不在本场参赛名单里时400(self):
        outsider = Registration.objects.filter(item=self.sprint, status="待审核").first()
        body = self.assertFieldError(self.enter([row(outsider, "11.0")]), "results")
        self.assertIn("不在本场赛程的参赛名单里", body["data"]["results"][0])

    def test_同一运动员出现多次时400(self):
        body = self.assertFieldError(
            self.enter([row(self.approved[0], "11.0"), row(self.approved[0], "12.0")]), "results"
        )
        self.assertIn("同一运动员出现了多次", body["data"]["results"][0])

    def test_弃权或犯规却填了成绩时400(self):
        for remark in ("弃权", "犯规"):
            with self.subTest(remark=remark):
                body = self.assertFieldError(
                    self.enter([row(self.approved[0], "11.0", remark)]), "results"
                )
                self.assertIn("成绩须为空", body["data"]["results"][0])

    def test_备注值非法时400(self):
        payload = {"registration_id": self.approved[0].pk, "score": "11.0", "remark": "退赛"}
        self.assertFieldError(self.enter([payload]), "results")

    def test_成绩为负数小数位过多或不是数字时400(self):
        for score in ("-1", "1.2345", "abc"):
            with self.subTest(score=score):
                self.assertFieldError(self.enter([row(self.approved[0], score)]), "results")

    def test_缺少成绩列表时400(self):
        for payload in ({}, {"submit": True, "results": []}):
            with self.subTest(payload=payload):
                self.assertFieldError(self.client.post(results_url(self.race), payload), "results")

    def test_赛程不存在时404(self):
        self.assertEnvelope(self.client.get("/api/v1/schedules/999999/results"), 404)
        response = self.client.post(
            "/api/v1/schedules/999999/results",
            {"submit": False, "results": [row(self.approved[0])]},
        )
        self.assertEnvelope(response, 404)


def past(minutes=60):
    """minutes 分钟前（已结束的比赛用的开始时间）"""
    return timezone.now() - timedelta(minutes=minutes)
