"""F-12 赛程编排（需要 schedule.arrange）：POST /api/v1/schedules。

规则 R-05（只对审核通过的报名编排）、R-06（场地与裁判的时间不得冲突），以及参赛名单的自动分配。
"""

from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Permission, Role, User
from apps.accounts.tests.helpers import (
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.events.tests.helpers import make_event, make_item, make_registration
from apps.results.models import Result
from apps.schedules.models import Schedule
from apps.schedules.tests.helpers import (
    APPROVED,
    MISSING_ID,
    SCHEDULES_URL,
    ScheduleApiTest,
    arrange_payload,
    at,
    make_schedule,
)

# 赛事第一天相对今天的天数
DAY = 10
ALL_ARRANGED = "该项目审核通过的报名都已编排"
FINAL_EXISTS = "该项目的决赛已经编排过，不能重复编排"
VENUE_CONFLICT = "同一场地同一时间已有赛程"
JUDGE_CONFLICT = "该裁判同一时间已有执裁的赛程"


def reg_ids(data):
    """响应里的参赛名单（报名的编号）"""
    return [row["registration_id"] for row in data["results"]]


def submit_prelim(schedule, scores):
    """给一场预赛填上成绩并标记为已提交（待发布）。scores 是 {报名: (成绩, 备注)}"""
    for registration, (score, remark) in scores.items():
        schedule.results.filter(registration=registration).update(
            score=score, remark=remark, entered_at=timezone.now()
        )
    Schedule.objects.filter(pk=schedule.pk).update(result_status=Schedule.ResultStatus.PENDING)


class ArrangeTest(ScheduleApiTest):
    def arrange(self, item=None, judge=None, start=None, **overrides):
        payload = arrange_payload(item or self.sprint, judge or self.judge, start or at(DAY))
        payload.update(overrides)
        return self.client.post(SCHEDULES_URL, payload)

    def approved_on(self, item, count):
        """给 item 现造 count 名运动员与等量的已通过报名"""
        base = User.objects.count()
        athletes = [
            make_athlete(f"player{base + index:03d}", student_no=f"2030{base + index:04d}")
            for index in range(count)
        ]
        return [
            make_registration(athlete, item, status=APPROVED, reviewer=self.admin, remark="通过")
            for athlete in athletes
        ]

    def test_编排预赛返回201且带参赛名单(self):
        data = self.assertSuccess(self.arrange(), 201)
        start = at(DAY)
        self.assertEqual(data["schedule_no"], f"KC{timezone.localdate(start):%Y%m%d}001")
        self.assertEqual(data["round"], "预赛")
        self.assertEqual(data["heat_no"], 1)
        self.assertEqual(data["round_label"], "预赛 第 1 组")
        self.assertEqual(data["start_time"], start.isoformat())
        self.assertEqual(data["end_time"], (start + timedelta(minutes=30)).isoformat())
        self.assertEqual(data["duration_minutes"], 30)
        self.assertEqual(data["venue"], "径赛跑道")
        self.assertEqual(data["judge"], self.judge.pk)
        self.assertEqual(data["judge_name"], "刘裁判")
        self.assertEqual(data["published"], 0)
        self.assertEqual(data["status"], "未开始")
        self.assertEqual(data["result_status"], "未录入")
        self.assertEqual(data["participant_count"], 6)
        self.assertEqual(data["item_name"], "男子 100 米")
        self.assertEqual(data["event_name"], "2026 年校秋季田径运动会")
        self.assertEqual(data["rank_rule_label"], "用时短者名次在前")
        self.assertEqual(data["score_unit"], "秒")

    def test_参赛名单是全部已通过的报名并按报名编号排序(self):
        data = self.assertSuccess(self.arrange(), 201)
        self.assertEqual(reg_ids(data), [registration.pk for registration in self.approved])
        self.assertEqual(data["results"][0]["name"], "运动员01")
        self.assertEqual(data["results"][0]["score"], None)
        self.assertEqual(data["results"][0]["remark"], "正常")

    def test_待审核与已驳回的报名不排入赛程(self):
        data = self.assertSuccess(self.arrange(), 201)
        self.assertEqual(reg_ids(data), [registration.pk for registration in self.approved])
        self.assertEqual(Result.objects.filter(registration__user=self.athletes[6]).count(), 0)
        self.assertEqual(Result.objects.filter(registration__user=self.athletes[7]).count(), 0)

    def test_编排后每名参赛运动员有一条空的成绩记录(self):
        self.assertSuccess(self.arrange(), 201)
        rows = Result.objects.all()
        self.assertEqual(rows.count(), 6)
        for row in rows:
            self.assertIsNone(row.score)
            self.assertEqual(row.remark, "正常")
            self.assertIsNone(row.rank)
            self.assertEqual(row.points, 0)
            self.assertIsNone(row.entered_at)

    def test_预赛按本场人数分组且组号依次递增(self):
        first = self.assertSuccess(self.arrange(capacity=4), 201)
        self.assertEqual(len(first["results"]), 4)
        self.assertEqual(first["round_label"], "预赛 第 1 组")
        second = self.assertSuccess(self.arrange(start=at(DAY, 11), capacity=4), 201)
        # 只剩 2 人没排，不足本场人数时把剩下的全部排进去
        self.assertEqual(len(second["results"]), 2)
        self.assertEqual(second["round_label"], "预赛 第 2 组")
        self.assertEqual(second["schedule_no"][-3:], "002")
        self.assertFalse(set(reg_ids(first)) & set(reg_ids(second)))
        self.assertRejected(self.arrange(start=at(DAY, 13)), ALL_ARRANGED)

    def test_决赛取预赛成绩靠前的运动员_径赛按用时升序(self):
        scores = {
            self.approved[0]: ("12.5", "正常"),
            self.approved[1]: ("11.2", "正常"),
            self.approved[2]: ("13.0", "正常"),
            # 未录成绩、弃权的不进决赛
            self.approved[3]: (None, "正常"),
            self.approved[4]: (None, "弃权"),
            self.approved[5]: ("11.8", "正常"),
        }
        submit_prelim(
            make_schedule(self.sprint, at(DAY), self.judge, participants=self.approved), scores
        )
        data = self.assertSuccess(self.arrange(round="决赛", start=at(DAY, 15)), 201)
        self.assertEqual(data["round_label"], "决赛")
        self.assertEqual(data["heat_no"], 0)
        self.assertEqual(reg_ids(data), [self.approved[n].pk for n in (1, 5, 0, 2)])

    def test_决赛取预赛成绩靠前的运动员_田赛按成绩降序(self):
        approved = self.approved_on(self.jump, 5)
        submit_prelim(
            make_schedule(self.jump, at(DAY), self.judge, participants=approved),
            {
                approved[0]: ("6.10", "正常"),
                approved[1]: ("7.25", "正常"),
                approved[2]: ("5.80", "正常"),
                approved[3]: ("7.25", "正常"),
                approved[4]: (None, "犯规"),
            },
        )
        data = self.assertSuccess(self.arrange(self.jump, start=at(DAY, 15), round="决赛"), 201)
        # 成绩相同的按报名编号先后
        self.assertEqual(reg_ids(data), [approved[n].pk for n in (1, 3, 0, 2)])

    def test_决赛默认取预赛成绩靠前的八人(self):
        approved = self.approved_on(self.jump, 10)
        submit_prelim(
            make_schedule(self.jump, at(DAY), self.judge, participants=approved),
            {
                registration: (f"{20 - index}.{index:02d}", "正常")
                for index, registration in enumerate(approved)
            },
        )
        data = self.assertSuccess(self.arrange(self.jump, start=at(DAY, 15), round="决赛"), 201)
        self.assertEqual(len(data["results"]), 8)
        self.assertEqual(reg_ids(data)[0], approved[0].pk, "成绩最好的排第一")
        self.assertNotIn(approved[9].pk, reg_ids(data), "第 10 名进不了决赛")

    def test_决赛可以指定本场人数(self):
        approved = self.approved_on(self.jump, 6)
        submit_prelim(
            make_schedule(self.jump, at(DAY), self.judge, participants=approved),
            {
                registration: (f"{20 - index}", "正常")
                for index, registration in enumerate(approved)
            },
        )
        data = self.assertSuccess(
            self.arrange(self.jump, start=at(DAY, 15), round="决赛", capacity=3), 201
        )
        self.assertEqual(reg_ids(data), [approved[n].pk for n in (0, 1, 2)])

    def test_项目没有预赛时决赛取全部已通过的报名(self):
        approved = self.approved_on(self.jump, 3)
        data = self.assertSuccess(self.arrange(self.jump, start=at(DAY, 15), round="决赛"), 201)
        self.assertEqual(reg_ids(data), [registration.pk for registration in approved])

    def test_预赛成绩还没有提交时不能编排决赛(self):
        make_schedule(
            self.sprint, at(DAY), self.judge, participants=self.approved, result_status="录入中"
        )
        self.assertRejected(
            self.arrange(round="决赛", start=at(DAY, 15)), "预赛成绩还没有提交，暂不能编排决赛"
        )

    def test_预赛成绩全是弃权时不能编排决赛(self):
        submit_prelim(
            make_schedule(self.sprint, at(DAY), self.judge, participants=self.approved),
            {registration: (None, "弃权") for registration in self.approved},
        )
        self.assertRejected(
            self.arrange(round="决赛", start=at(DAY, 15)),
            "预赛成绩里没有有效成绩，没有可编排进决赛的运动员",
        )

    def test_同一项目不能编排两场决赛(self):
        make_schedule(
            self.sprint, at(DAY), self.judge, round="决赛", heat_no=0, participants=self.approved
        )
        self.assertRejected(self.arrange(round="决赛", start=at(DAY, 15)), FINAL_EXISTS)

    def test_项目还没有审核通过的报名时不能编排(self):
        empty = make_item(self.event, "男子铅球", unit="米", rank_rule="desc")
        self.assertRejected(self.arrange(empty), "该项目还没有审核通过的报名，不能编排")

    def test_同一天的赛程编号连续且换一天从头开始(self):
        self.assertEqual(self.assertSuccess(self.arrange(), 201)["schedule_no"][-3:], "001")
        self.approved_on(self.jump, 2)
        second = self.arrange(self.jump, self.judge2, at(DAY, 11), venue="田赛区")
        self.assertEqual(self.assertSuccess(second, 201)["schedule_no"][-3:], "002")
        shot = make_item(self.event, "男子铅球", unit="米", rank_rule="desc")
        self.approved_on(shot, 1)
        number = self.assertSuccess(
            self.arrange(shot, self.judge2, at(DAY + 1), venue="田赛区"), 201
        )["schedule_no"]
        self.assertEqual(number, f"KC{timezone.localdate(at(DAY + 1)):%Y%m%d}001")


class ArrangeConflictTest(ScheduleApiTest):
    """规则 R-06。数据集里另有一场 09:00 至 09:30、在径赛跑道、由 judge01 执裁的赛程"""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.existing = make_schedule(cls.sprint, at(DAY), cls.judge, participants=cls.approved)

    def arrange_jump(self, start, **overrides):
        """在跳远上编排一场由 judge02 执裁的赛程"""
        make_registration(self.athletes[6], self.jump, status=APPROVED, reviewer=self.admin)
        payload = arrange_payload(
            self.jump, self.judge2, start, venue=overrides.pop("venue", "田赛区")
        )
        payload.update(overrides)
        return self.client.post(SCHEDULES_URL, payload)

    def assertRejected(self, response, reason):
        """被拒：409，reason 以 reason 开头并指出与哪一场冲突；返回响应体"""
        body = self.assertEnvelope(response, 409)
        self.assertTrue(
            body["data"]["reason"].startswith(reason),
            f"reason 应以「{reason}」开头，实际：{body['data']['reason']}",
        )
        self.assertIn(
            self.existing.schedule_no, body["data"]["reason"], "reason 应写明冲突的赛程编号"
        )
        self.assertEqual(body["data"]["schedule_id"], self.existing.pk)
        self.assertFalse(
            Schedule.objects.filter(item=self.jump).exists(), "被拒绝的编排不应留下赛程"
        )
        return body

    def test_后一场在前一场结束前开始且在同一场地时拒绝(self):
        # 新赛程 09:10 至 09:40
        self.assertRejected(self.arrange_jump(at(DAY, 9, 10), venue="径赛跑道"), VENUE_CONFLICT)

    def test_后一场在前一场开始前开始却在前一场结束后才结束时拒绝(self):
        # 新赛程 08:40 至 09:10
        self.assertRejected(self.arrange_jump(at(DAY, 8, 40), venue="径赛跑道"), VENUE_CONFLICT)

    def test_前一场结束的时刻正是后一场开始的时刻不算重叠(self):
        self.assertSuccess(self.arrange_jump(at(DAY, 9, 30), venue="径赛跑道"), 201)

    def test_后一场在前一场结束之后开始不算重叠(self):
        self.assertSuccess(self.arrange_jump(at(DAY, 10), venue="径赛跑道"), 201)

    def test_后一场在前一场开始前结束不算重叠(self):
        self.assertSuccess(self.arrange_jump(at(DAY, 8, 20), venue="径赛跑道"), 201)

    def test_不同场地同一时间可以编排(self):
        self.assertSuccess(self.arrange_jump(at(DAY, 9, 10)), 201)

    def test_同一裁判时间重叠时拒绝(self):
        self.assertRejected(self.arrange_jump(at(DAY, 9, 10), judge=self.judge.pk), JUDGE_CONFLICT)

    def test_不同裁判同一时间可以编排(self):
        self.assertSuccess(self.arrange_jump(at(DAY, 9, 10)), 201)


class ArrangeValidationTest(ScheduleApiTest):
    def arrange(self, **overrides):
        payload = arrange_payload(self.sprint, self.judge, at(DAY))
        payload.update(overrides)
        return self.client.post(SCHEDULES_URL, payload)

    def test_比赛时间不在赛事比赛日期内时400并指向start_time(self):
        self.assertFieldError(self.arrange(start_time=at(DAY - 5).isoformat()), "start_time")

    def test_录入裁判是管理员或运动员时400并指向judge(self):
        for user in (self.admin, self.athletes[0]):
            with self.subTest(role=user.role.code):
                self.assertFieldError(self.arrange(judge=user.pk), "judge")

    def test_录入裁判被禁用时400并指向judge(self):
        self.judge.status = User.Status.DISABLED
        self.judge.save(update_fields=["status"])
        self.assertFieldError(self.arrange(), "judge")

    def test_录入裁判不存在时400并指向judge(self):
        self.assertFieldError(self.arrange(judge=MISSING_ID), "judge")

    def test_本场人数小于1时400并指向capacity(self):
        self.assertFieldError(self.arrange(capacity=0), "capacity")

    def test_预计时长超过一天时400并指向duration_minutes(self):
        limit = Schedule.MAX_DURATION
        self.assertFieldError(self.arrange(duration_minutes=limit + 1), "duration_minutes")

    def test_场地只有空白时400并指向venue(self):
        self.assertFieldError(self.arrange(venue="   "), "venue")

    def test_轮次值非法时400并指向round(self):
        self.assertFieldError(self.arrange(round="半决赛"), "round")

    def test_项目不存在时404(self):
        self.assertEnvelope(self.arrange(item_id=MISSING_ID), 404)

    def test_缺少必填项时400并指向该字段(self):
        for field in ("item_id", "round", "start_time", "venue", "judge"):
            payload = arrange_payload(self.sprint, self.judge, at(DAY))
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.post(SCHEDULES_URL, payload), field)


class ArrangePermissionTest(APITestCase, EnvelopeAssertions):
    """管理员、裁判、运动员各一人；一个项目上有一条已通过的报名"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.judge = make_judge("judge01")
        cls.athlete = make_athlete("athlete01", student_no="20230001")
        cls.event = make_event(
            "运动会", start=10, end=11, status="报名中", reg_start=-48, reg_deadline=48
        )
        cls.item = make_item(cls.event, "男子 100 米")
        make_registration(cls.athlete, cls.item, status=APPROVED, reviewer=cls.admin)

    def payload(self):
        return arrange_payload(self.item, self.judge, at(10))

    def test_未登录不能编排(self):
        self.assertEnvelope(
            self.client.post(SCHEDULES_URL, self.payload()), 401, message="请先登录"
        )

    def test_裁判与运动员默认不能编排(self):
        for user in (self.judge, self.athlete):
            with self.subTest(role=user.role.code):
                self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
                self.assertEnvelope(self.client.post(SCHEDULES_URL, self.payload()), 403)
        self.assertFalse(Schedule.objects.exists())

    def test_被授予赛程编排权限的裁判可以编排(self):
        Role.objects.get(code="judge").permissions.add(
            Permission.objects.get(code="schedule.arrange")
        )
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertSuccess(self.client.post(SCHEDULES_URL, self.payload()), 201)
