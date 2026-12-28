"""F-05 赛事发布 / 修改 / 删除（需要 event.manage）：/api/v1/events 的 POST、PUT、DELETE。

保存时的状态自动变更在这里经接口验证；规则本身的用例见 test_event_status.py。
"""

from rest_framework.test import APITestCase

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import (
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.events.models import Event
from apps.events.tests.helpers import (
    EVENTS_URL,
    MISSING_ID,
    AdminApiTest,
    days_from_today,
    detail_url,
    event_payload,
    make_open_event,
    make_registration,
)
from apps.notices.models import Notice
from apps.notices.tests.helpers import make_notice


class EventCreateTest(AdminApiTest):
    def create(self, **overrides):
        return self.client.post(EVENTS_URL, event_payload(**overrides))

    def test_发布赛事返回201(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertEqual(data["name"], "2027 年校春季田径运动会")
        self.assertTrue(Event.objects.filter(name="2027 年校春季田径运动会").exists())

    def test_响应是赛事详情(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertIn("items", data, "发布后的响应应与详情一致")
        self.assertEqual(data["items"], [])
        self.assertEqual(data["entry_limit"], 2)

    def test_发布后入库的字段(self):
        data = self.assertSuccess(self.create(), 201)
        event = Event.objects.get(pk=data["id"])
        self.assertEqual(event.start_date, days_from_today(30))
        self.assertEqual(event.end_date, days_from_today(31))
        self.assertEqual(event.venue, "校田径场")
        self.assertEqual(event.organizer, "校体育运动委员会")
        self.assertEqual(event.description, "面向全校学生的年度田径运动会")
        self.assertIsNotNone(event.reg_start)
        self.assertIsNotNone(event.reg_deadline)

    def test_创建人是当前管理员(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertEqual(Event.objects.get(pk=data["id"]).created_by, self.admin)

    def test_不传状态时默认为未开始(self):
        payload = event_payload()
        del payload["status"]
        data = self.assertSuccess(self.client.post(EVENTS_URL, payload), 201)
        self.assertEqual(data["status"], "未开始")

    def test_留空的选填项保存为NULL(self):
        data = self.assertSuccess(
            self.create(venue="", organizer="", description="", reg_start=None, reg_deadline=None),
            201,
        )
        for field in ("venue", "organizer", "description", "reg_start", "reg_deadline"):
            self.assertIsNone(data[field], f"{field} 留空时应为空")
        event = Event.objects.get(pk=data["id"])
        self.assertIsNone(event.venue)
        self.assertIsNone(event.reg_deadline)

    def test_报名开始与截止时间按本地时间入库(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertEqual(
            data["reg_start"], f"{days_from_today(10)}T09:00:00+08:00", "请求体里写的是本地时间"
        )
        self.assertEqual(data["reg_deadline"], f"{days_from_today(29)}T23:59:59+08:00")

    def test_今天开赛的赛事发布后即为进行中(self):
        data = self.assertSuccess(
            self.create(
                start_date=days_from_today(0).isoformat(),
                end_date=days_from_today(2).isoformat(),
                reg_start=None,
                reg_deadline=None,
            ),
            201,
        )
        self.assertEqual(data["status"], "进行中")

    def test_已过结束日期的赛事发布后即为已结束(self):
        data = self.assertSuccess(
            self.create(
                start_date=days_from_today(-10).isoformat(),
                end_date=days_from_today(-9).isoformat(),
                reg_start=None,
                reg_deadline=None,
            ),
            201,
        )
        self.assertEqual(data["status"], "已结束")

    def test_到了报名开始时间的赛事发布后即为报名中(self):
        data = self.assertSuccess(self.create(reg_start="2020-01-01T00:00:00"), 201)
        self.assertEqual(data["status"], "报名中")

    def test_选了报名中但还没到报名开始时间时保持报名中(self):
        data = self.assertSuccess(self.create(status="报名中"), 201)
        self.assertEqual(data["status"], "报名中")

    def test_发布同名赛事不被拒绝(self):
        self.assertSuccess(self.create(), 201)
        self.assertSuccess(self.create(), 201)
        self.assertEqual(Event.objects.filter(name="2027 年校春季田径运动会").count(), 2)

    def test_名称只有空白时400并指向name(self):
        self.assertFieldError(self.create(name="   "), "name")

    def test_名称超过100字时400并指向name(self):
        self.assertFieldError(self.create(name="运" * 101), "name")

    def test_结束日期早于开始日期时400并指向end_date(self):
        body = self.assertFieldError(
            self.create(end_date=days_from_today(29).isoformat()), "end_date"
        )
        self.assertIn("结束日期不能早于开始日期", body["data"]["end_date"])

    def test_报名截止时间不早于开始日期时400并指向reg_deadline(self):
        for days in (30, 31):
            with self.subTest(deadline=days_from_today(days)):
                body = self.assertFieldError(
                    self.create(reg_deadline=f"{days_from_today(days)}T23:59:59"), "reg_deadline"
                )
                self.assertIn("报名截止时间须早于开始日期", body["data"]["reg_deadline"])

    def test_填了报名开始时间但没填截止时间时400并指向reg_deadline(self):
        self.assertFieldError(self.create(reg_deadline=None), "reg_deadline")

    def test_报名开始时间不早于截止时间时400并指向reg_start(self):
        self.assertFieldError(
            self.create(
                reg_start=f"{days_from_today(29)}T23:59:59",
                reg_deadline=f"{days_from_today(29)}T09:00:00",
            ),
            "reg_start",
        )

    def test_状态值非法时400并指向status(self):
        self.assertFieldError(self.create(status="已取消"), "status")

    def test_日期格式不正确时400并指向该字段(self):
        for field in ("start_date", "end_date"):
            with self.subTest(field=field):
                self.assertFieldError(self.create(**{field: "2027/04/10"}), field)

    def test_报名截止时间格式不正确时400并指向reg_deadline(self):
        self.assertFieldError(self.create(reg_deadline="开赛前"), "reg_deadline")

    def test_简介超过2000字时400并指向description(self):
        self.assertFieldError(self.create(description="介" * 2001), "description")

    def test_缺少必填项时400并指向该字段(self):
        for field in ("name", "start_date", "end_date"):
            payload = event_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.post(EVENTS_URL, payload), field)


class EventUpdateTest(AdminApiTest):
    def update(self, event=None, **overrides):
        payload = event_payload(**overrides)
        return self.client.put(detail_url(event or self.event), payload)

    def test_PUT修改赛事的基本信息(self):
        data = self.assertSuccess(self.update(name="新名称", venue="体育馆", organizer="学生会"))
        self.assertEqual(data["name"], "新名称")
        self.assertEqual(data["venue"], "体育馆")
        self.event.refresh_from_db()
        self.assertEqual(self.event.name, "新名称")
        self.assertEqual(self.event.organizer, "学生会")

    def test_PUT留空的选填项被清空(self):
        self.assertSuccess(self.update(venue="", organizer="", description=""))
        self.event.refresh_from_db()
        self.assertIsNone(self.event.venue)
        self.assertIsNone(self.event.organizer)
        self.assertIsNone(self.event.description)

    def test_修改不会改动创建人(self):
        self.assertSuccess(self.update())
        self.event.refresh_from_db()
        self.assertEqual(self.event.created_by, self.admin)

    def test_响应带该赛事的比赛项目(self):
        data = self.assertSuccess(self.update())
        self.assertEqual(
            [item["id"] for item in data["items"]],
            [self.sprint.pk, self.long_jump.pk, self.shot_put.pk],
        )

    def test_不传状态时保持原状态(self):
        payload = event_payload()
        del payload["status"]
        data = self.assertSuccess(self.client.put(detail_url(self.event), payload))
        self.assertEqual(data["status"], "报名中")

    def test_状态传空时也保持原状态(self):
        data = self.assertSuccess(self.update(status=None))
        self.assertEqual(data["status"], "报名中")

    def test_传了状态时按传入的修改(self):
        data = self.assertSuccess(self.update(status="未开始"))
        self.assertEqual(data["status"], "未开始")

    def test_传了报名中但还没到报名开始时间时保持报名中(self):
        self.event.status = Event.Status.NOT_STARTED
        self.event.save(update_fields=["status"])
        data = self.assertSuccess(self.update(status="报名中"))
        self.assertEqual(data["status"], "报名中")

    def test_传了报名中但已过截止时间时转为未开始(self):
        data = self.assertSuccess(
            self.update(
                reg_start="2020-01-01T00:00:00", reg_deadline="2020-01-02T00:00:00", status="报名中"
            )
        )
        self.assertEqual(data["status"], "未开始")

    def test_把开始日期改到今天后状态变为进行中(self):
        data = self.assertSuccess(
            self.update(
                start_date=days_from_today(0).isoformat(), reg_start=None, reg_deadline=None
            )
        )
        self.assertEqual(data["status"], "进行中")

    def test_把结束日期改到过去后状态变为已结束(self):
        data = self.assertSuccess(
            self.update(
                start_date=days_from_today(-5).isoformat(),
                end_date=days_from_today(-1).isoformat(),
                reg_start=None,
                reg_deadline=None,
            )
        )
        self.assertEqual(data["status"], "已结束")

    def test_手动提前结束的赛事保存后仍为已结束(self):
        data = self.assertSuccess(self.update(status="已结束"))
        self.assertEqual(data["status"], "已结束")

    def test_已结束的赛事改回未开始且尚未开赛时保持未开始(self):
        self.event.status = Event.Status.FINISHED
        self.event.save(update_fields=["status"])
        data = self.assertSuccess(self.update(status="未开始"))
        self.assertEqual(data["status"], "未开始")

    def test_校验不通过时赛事不被修改(self):
        self.assertFieldError(
            self.update(name="新名称", end_date=days_from_today(1).isoformat()), "end_date"
        )
        self.event.refresh_from_db()
        self.assertEqual(self.event.name, "2026 年校秋季田径运动会")

    def test_PUT缺少必填项时400并指向该字段(self):
        for field in ("name", "start_date", "end_date"):
            payload = event_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.put(detail_url(self.event), payload), field)

    def test_操作不存在的赛事返回404(self):
        self.assertEnvelope(self.client.put(f"{EVENTS_URL}/{MISSING_ID}", event_payload()), 404)


class EventDeleteTest(AdminApiTest):
    def test_删除没有报名的赛事返回200(self):
        self.assertSuccess(self.client.delete(detail_url(self.event)), 200, message="删除成功")
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())

    def test_删除赛事时连同它的比赛项目一起删除(self):
        self.client.delete(detail_url(self.event))
        self.assertEqual(self.event.items.count(), 0)

    def test_已有报名的赛事不能删除(self):
        make_registration(self.athlete, self.sprint)
        body = self.assertEnvelope(
            self.client.delete(detail_url(self.event)), 409, message="该赛事已有报名，不能删除"
        )
        self.assertEqual(body["data"]["event_id"], self.event.pk)
        self.assertEqual(body["data"]["reason"], "该赛事已有报名，不能删除")

    def test_删除被拒绝后赛事项目与报名都还在(self):
        registration = make_registration(self.athlete, self.sprint)
        self.client.delete(detail_url(self.event))
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
        self.assertEqual(self.event.items.count(), 3)
        self.assertTrue(
            self.event.items.get(pk=self.sprint.pk)
            .registrations.filter(pk=registration.pk)
            .exists()
        )

    def test_被驳回的报名也算已有报名(self):
        make_registration(self.athlete, self.sprint, status="已驳回")
        self.assertEnvelope(self.client.delete(detail_url(self.event)), 409)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_已有公告的赛事不能删除(self):
        make_notice("冬季长跑赛报名截止提醒", event=self.event, created_by=self.admin)
        body = self.assertEnvelope(
            self.client.delete(detail_url(self.event)), 409, message="该赛事已有公告，不能删除"
        )
        self.assertEqual(body["data"]["event_id"], self.event.pk)
        self.assertEqual(body["data"]["reason"], "该赛事已有公告，不能删除")
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_只关联草稿的赛事也不能删除(self):
        make_notice(
            "11 月 15 日决赛赛程安排",
            status=Notice.Status.DRAFT,
            event=self.event,
            created_by=self.admin,
        )
        self.assertEnvelope(self.client.delete(detail_url(self.event)), 409)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_不关联该赛事的公告不影响删除(self):
        make_notice("系统维护通知", created_by=self.admin)
        self.assertSuccess(self.client.delete(detail_url(self.event)), 200, message="删除成功")

    def test_操作不存在的赛事返回404(self):
        self.assertEnvelope(self.client.delete(f"{EVENTS_URL}/{MISSING_ID}"), 404)


class EventMethodTest(AdminApiTest):
    """/events/{id} 只提供 GET、PUT、DELETE（方案 6.2 节）；/events 只提供 GET、POST"""

    def test_详情不支持PATCH(self):
        self.assertEnvelope(self.client.patch(detail_url(self.event), {"name": "x"}), 405)

    def test_列表不支持PUT与DELETE(self):
        self.assertEnvelope(self.client.put(EVENTS_URL, event_payload()), 405)
        self.assertEnvelope(self.client.delete(EVENTS_URL), 405)


class EventPermissionTest(APITestCase, EnvelopeAssertions):
    """管理员、裁判、运动员各一人，一场赛事"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.judge = make_judge("judge01")
        cls.athlete = make_athlete("athlete01", student_no="20230001")
        cls.event = make_open_event("2026 年校秋季田径运动会")

    def grant(self, code):
        role = Role.objects.get(code="judge")
        role.permissions.add(Permission.objects.get(code=code))

    def revoke(self, code):
        role = Role.objects.get(code="judge")
        role.permissions.remove(Permission.objects.get(code=code))

    def assertMaintainForbidden(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
        self.assertEnvelope(self.client.post(EVENTS_URL, event_payload()), 403)
        self.assertEnvelope(self.client.put(detail_url(self.event), event_payload()), 403)
        self.assertEnvelope(self.client.delete(detail_url(self.event)), 403)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists(), "被拒绝的删除不应生效")

    def test_未登录不能发布修改删除(self):
        self.assertEnvelope(self.client.post(EVENTS_URL, event_payload()), 401, message="请先登录")
        self.assertEnvelope(self.client.put(detail_url(self.event), event_payload()), 401)
        self.assertEnvelope(self.client.delete(detail_url(self.event)), 401)

    def test_裁判默认不能维护赛事(self):
        self.assertMaintainForbidden(self.judge)

    def test_运动员不能维护赛事(self):
        self.assertMaintainForbidden(self.athlete)

    def test_被授予赛事维护权限的裁判可以维护赛事(self):
        self.grant("event.manage")
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        created = self.assertSuccess(self.client.post(EVENTS_URL, event_payload()), 201)
        self.assertSuccess(self.client.put(detail_url(self.event), event_payload()))
        self.assertSuccess(
            self.client.delete(f"{EVENTS_URL}/{created['id']}"), 200, message="删除成功"
        )

    def test_权限被收回后下一次请求即被拒绝(self):
        self.grant("event.manage")
        self.revoke("event.manage")
        self.assertMaintainForbidden(self.judge)

    def test_管理员可以维护赛事(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        self.assertSuccess(self.client.post(EVENTS_URL, event_payload()), 201)
