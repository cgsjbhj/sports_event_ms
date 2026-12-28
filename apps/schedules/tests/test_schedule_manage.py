"""F-13 赛程发布、赛程的修改 / 删除 / 提前结束（需要 schedule.arrange）：
PATCH /schedules/{id}/publish、PUT 与 DELETE /schedules/{id}、PATCH /schedules/{id}/finish。
"""

from rest_framework.test import APIClient

from apps.accounts.tests.helpers import bearer
from apps.results.models import Result
from apps.schedules.models import Schedule
from apps.schedules.tests.helpers import (
    SCHEDULES_URL,
    ScheduleApiTest,
    at,
    detail_url,
    make_schedule,
)

DAY = 10
ENTERED = "该赛程已录入成绩，不能修改。需要更正时先由管理员撤回成绩"


def publish_url(schedule):
    return f"{detail_url(schedule)}/publish"


def finish_url(schedule):
    return f"{detail_url(schedule)}/finish"


def update_payload(judge, **overrides):
    payload = {
        "start_time": at(DAY, 14).isoformat(),
        "duration_minutes": 45,
        "venue": "田赛区",
        "judge": judge.pk,
    }
    payload.update(overrides)
    return payload


class PublishTest(ScheduleApiTest):
    def test_发布后published为1(self):
        schedule = make_schedule(
            self.sprint, at(DAY), self.judge, participants=self.approved, published=0
        )
        data = self.assertSuccess(self.client.patch(publish_url(schedule), {}))
        self.assertEqual(data["published"], 1)
        schedule.refresh_from_db()
        self.assertEqual(schedule.published, 1)

    def test_重复发布没有影响(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge, published=1)
        self.assertEqual(
            self.assertSuccess(self.client.patch(publish_url(schedule), {}))["published"], 1
        )

    def test_发布不存在的赛程返回404(self):
        self.assertEnvelope(self.client.patch(f"{SCHEDULES_URL}/999999/publish", {}), 404)

    def test_发布后公开的赛程列表能查到(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge, participants=self.approved)
        self.client.patch(publish_url(schedule), {})
        anonymous = APIClient()
        ids = [row["id"] for row in self.assertSuccess(anonymous.get(SCHEDULES_URL))["results"]]
        self.assertEqual(ids, [schedule.pk])

    def test_未登录不能发布(self):
        self.assertEnvelope(
            APIClient().patch(f"{SCHEDULES_URL}/1/publish", {}), 401, message="请先登录"
        )

    def test_裁判与运动员不能发布(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge, published=0)
        for user in (self.judge, self.athletes[0]):
            with self.subTest(role=user.role.code):
                self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
                self.assertEnvelope(self.client.patch(publish_url(schedule), {}), 403)
        schedule.refresh_from_db()
        self.assertEqual(schedule.published, 0)


class UpdateTest(ScheduleApiTest):
    def test_修改时间时长场地与裁判(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge, participants=self.approved)
        data = self.assertSuccess(
            self.client.put(detail_url(schedule), update_payload(self.judge2))
        )
        self.assertEqual(data["start_time"], at(DAY, 14).isoformat())
        self.assertEqual(data["end_time"], at(DAY, 14, 45).isoformat())
        self.assertEqual(data["duration_minutes"], 45)
        self.assertEqual(data["venue"], "田赛区")
        self.assertEqual(data["judge"], self.judge2.pk)
        self.assertEqual(data["judge_name"], "陈裁判")
        schedule.refresh_from_db()
        self.assertEqual(schedule.venue, "田赛区")
        self.assertEqual(schedule.judge, self.judge2)
        # 参赛名单不受影响
        self.assertEqual(schedule.results.count(), 6)

    def test_原样保存时不会与自己冲突(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge, participants=self.approved)
        payload = {
            "start_time": at(DAY).isoformat(),
            "duration_minutes": 30,
            "venue": "径赛跑道",
            "judge": self.judge.pk,
        }
        self.assertSuccess(self.client.put(detail_url(schedule), payload))

    def test_改到与别的赛程冲突的时间时409(self):
        first = make_schedule(self.sprint, at(DAY), self.judge, participants=self.approved)
        second = make_schedule(self.sprint, at(DAY, 14), self.judge2, venue="田赛区")
        response = self.client.put(
            detail_url(second),
            update_payload(self.judge2, start_time=at(DAY, 9, 5).isoformat(), venue="径赛跑道"),
        )
        body = self.assertEnvelope(response, 409)
        self.assertTrue(body["data"]["reason"].startswith("同一场地同一时间已有赛程"))
        self.assertEqual(body["data"]["schedule_id"], first.pk)
        second.refresh_from_db()
        self.assertEqual(second.venue, "田赛区", "被拒绝的修改不应生效")

    def test_已录入成绩的赛程不能修改(self):
        schedule = make_schedule(
            self.sprint, at(DAY), self.judge, participants=self.approved, result_status="录入中"
        )
        self.assertRejected(
            self.client.put(detail_url(schedule), update_payload(self.judge2, venue="径赛跑道")),
            ENTERED,
        )

    def test_裁判不是裁判账号时400并指向judge(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge)
        self.assertFieldError(
            self.client.put(detail_url(schedule), update_payload(self.admin)), "judge"
        )

    def test_比赛时间不在赛事比赛日期内时400并指向start_time(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge)
        payload = update_payload(self.judge, start_time=at(DAY - 5).isoformat())
        self.assertFieldError(self.client.put(detail_url(schedule), payload), "start_time")

    def test_修改不存在的赛程返回404(self):
        payload = update_payload(self.judge)
        self.assertEnvelope(self.client.put(f"{SCHEDULES_URL}/999999", payload), 404)


class DeleteTest(ScheduleApiTest):
    def test_删除没有成绩的赛程且连同参赛名单(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge, participants=self.approved)
        self.assertSuccess(self.client.delete(detail_url(schedule)), 200, message="删除成功")
        self.assertFalse(Schedule.objects.filter(pk=schedule.pk).exists())
        self.assertEqual(Result.objects.count(), 0, "参赛名单应随赛程一起删除")
        # 报名本身不受影响
        self.assertEqual(self.sprint.registrations.count(), 8)

    def test_已录入成绩的赛程不能删除(self):
        schedule = make_schedule(
            self.sprint, at(DAY), self.judge, participants=self.approved, result_status="待发布"
        )
        self.assertRejected(
            self.client.delete(detail_url(schedule)), ENTERED.replace("不能修改", "不能删除")
        )
        self.assertTrue(Schedule.objects.filter(pk=schedule.pk).exists())
        self.assertEqual(schedule.results.count(), 6)

    def test_删除不存在的赛程返回404(self):
        self.assertEnvelope(self.client.delete(f"{SCHEDULES_URL}/999999"), 404)


class FinishTest(ScheduleApiTest):
    """赛程在 10 天后才开始，缺省状态是未开始"""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.schedule = make_schedule(cls.sprint, at(DAY), cls.judge, participants=cls.approved)

    def test_管理员可以把赛程置为已结束(self):
        data = self.assertSuccess(self.client.patch(finish_url(self.schedule), {}))
        self.assertEqual(data["status"], "已结束")
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, "已结束")

    def test_重复结束没有影响(self):
        Schedule.objects.filter(pk=self.schedule.pk).update(status="已结束")
        data = self.assertSuccess(self.client.patch(finish_url(self.schedule), {}))
        self.assertEqual(data["status"], "已结束")

    def test_本场赛程的录入裁判可以结束比赛(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertSuccess(self.client.patch(finish_url(self.schedule), {}))

    def test_不是本场裁判的裁判不能结束比赛(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge2))
        self.assertEnvelope(self.client.patch(finish_url(self.schedule), {}), 403)
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.status, "未开始")

    def test_运动员不能结束比赛(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athletes[0]))
        self.assertEnvelope(self.client.patch(finish_url(self.schedule), {}), 403)

    def test_未登录不能结束比赛(self):
        self.assertEnvelope(
            APIClient().patch(finish_url(self.schedule), {}), 401, message="请先登录"
        )

    def test_结束不存在的赛程返回404(self):
        self.assertEnvelope(self.client.patch(f"{SCHEDULES_URL}/999999/finish", {}), 404)


class ScheduleMethodTest(ScheduleApiTest):
    """方案 6.2 只给 /schedules/{id} 定义了 PUT 与 DELETE（另有发布、结束两个动作）"""

    def test_详情地址不支持GET与PATCH(self):
        schedule = make_schedule(self.sprint, at(DAY), self.judge)
        for method in ("get", "patch"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(detail_url(schedule), {})
                self.assertEnvelope(response, 405)
