"""F-06 比赛项目维护（需要 event.manage）：
POST /api/v1/events/{id}/items、PUT 与 DELETE /api/v1/items/{id}。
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
from apps.events.models import EventItem
from apps.events.tests.helpers import (
    MISSING_ID,
    AdminApiTest,
    item_payload,
    item_url,
    items_url,
    make_open_event,
    make_registration,
)


class EventItemCreateTest(AdminApiTest):
    def create(self, **overrides):
        return self.client.post(items_url(self.event), item_payload(**overrides))

    def test_新增项目返回201且属于所选赛事(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertEqual(data["name"], "男子 100 米")
        item = EventItem.objects.get(pk=data["id"])
        self.assertEqual(item.event, self.event)
        self.assertEqual(item.group_name, "男子组")
        self.assertEqual(item.format, "预赛 + 决赛")
        self.assertEqual(item.rank_rule, "asc")
        self.assertEqual(item.unit, "秒")
        self.assertEqual(item.max_entries, 100)
        self.assertEqual(item.rule, "按预赛成绩取前 8 名进入决赛")

    def test_新增项目的响应带排名规则的说法与统计(self):
        data = self.assertSuccess(self.create(rank_rule="desc", unit="米"), 201)
        self.assertEqual(data["event"], self.event.pk)
        self.assertEqual(data["rank_rule_label"], "成绩大者名次在前")
        self.assertEqual(data["registered"], 0)
        self.assertFalse(data["is_full"])

    def test_留空的选填项保存为NULL(self):
        data = self.assertSuccess(self.create(format="", rule=""), 201)
        self.assertIsNone(data["format"])
        self.assertIsNone(data["rule"])
        item = EventItem.objects.get(pk=data["id"])
        self.assertIsNone(item.format)
        self.assertIsNone(item.rule)

    def test_新增的项目排在所属赛事项目列表的末尾(self):
        data = self.assertSuccess(self.create(name="男子 200 米"), 201)
        detail = self.assertSuccess(self.client.get(f"/api/v1/events/{self.event.pk}"))
        self.assertEqual(
            [item["id"] for item in detail["items"]],
            [self.sprint.pk, self.long_jump.pk, self.shot_put.pk, data["id"]],
        )

    def test_名称只有空白时400并指向name(self):
        self.assertFieldError(self.create(name="  "), "name")

    def test_名称超过50字时400并指向name(self):
        self.assertFieldError(self.create(name="米" * 51), "name")

    def test_组别只有空白时400并指向group_name(self):
        self.assertFieldError(self.create(group_name=" "), "group_name")

    def test_组别超过20字时400并指向group_name(self):
        self.assertFieldError(self.create(group_name="组" * 21), "group_name")

    def test_赛制超过50字时400并指向format(self):
        self.assertFieldError(self.create(format="制" * 51), "format")

    def test_竞赛规则超过2000字时400并指向rule(self):
        self.assertFieldError(self.create(rule="则" * 2001), "rule")

    def test_排名规则非法时400并指向rank_rule(self):
        for value in ("ASC", "down", "最快"):
            with self.subTest(rank_rule=value):
                self.assertFieldError(self.create(rank_rule=value), "rank_rule")

    def test_成绩单位非法时400并指向unit(self):
        for value in ("分钟", "公里", ""):
            with self.subTest(unit=value):
                self.assertFieldError(self.create(unit=value), "unit")

    def test_限报人数不是正整数时400并指向max_entries(self):
        for value in (0, -1, 1.5, "二十", 10000):
            with self.subTest(max_entries=value):
                self.assertFieldError(self.create(max_entries=value), "max_entries")

    def test_缺少必填项时400并指向该字段(self):
        for field in ("name", "group_name", "rank_rule", "unit", "max_entries"):
            payload = item_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.post(items_url(self.event), payload), field)

    def test_赛事不存在时404(self):
        self.assertEnvelope(
            self.client.post(f"/api/v1/events/{MISSING_ID}/items", item_payload()), 404
        )


class EventItemUpdateTest(AdminApiTest):
    def update(self, item=None, **overrides):
        return self.client.put(item_url(item or self.sprint), item_payload(**overrides))

    def test_PUT修改项目(self):
        data = self.assertSuccess(
            self.update(name="男子 200 米", max_entries=60, rank_rule="desc", unit="米")
        )
        self.assertEqual(data["name"], "男子 200 米")
        self.assertEqual(data["max_entries"], 60)
        self.assertEqual(data["rank_rule"], "desc")
        self.assertEqual(data["unit"], "米")
        self.sprint.refresh_from_db()
        self.assertEqual(self.sprint.name, "男子 200 米")
        self.assertEqual(self.sprint.max_entries, 60)

    def test_PUT留空的赛制与规则被清空(self):
        self.assertSuccess(self.update(format="", rule=""))
        self.sprint.refresh_from_db()
        self.assertIsNone(self.sprint.format)
        self.assertIsNone(self.sprint.rule)

    def test_修改不会把项目挪到别的赛事(self):
        self.update()
        self.sprint.refresh_from_db()
        self.assertEqual(self.sprint.event, self.event)

    def test_修改后响应带最新的已报人数与是否满员(self):
        make_registration(self.athlete, self.sprint)
        data = self.assertSuccess(self.update(max_entries=1))
        self.assertEqual(data["registered"], 1)
        self.assertTrue(data["is_full"], "限报调到 1 人、已报 1 人")

    def test_限报人数可以调到等于已报人数(self):
        make_registration(self.athlete, self.sprint)
        other = make_athlete("athlete02", student_no="20230002")
        make_registration(other, self.sprint)
        self.assertSuccess(self.update(max_entries=2))
        self.sprint.refresh_from_db()
        self.assertEqual(self.sprint.max_entries, 2)

    def test_限报人数不能小于已报人数(self):
        make_registration(self.athlete, self.sprint)
        other = make_athlete("athlete02", student_no="20230002")
        make_registration(other, self.sprint)
        body = self.assertEnvelope(
            self.update(max_entries=1), 409, message="限报人数不能小于已报人数（2）"
        )
        self.assertEqual(body["data"]["item_id"], self.sprint.pk)
        self.assertIn("reason", body["data"])
        self.sprint.refresh_from_db()
        self.assertEqual(self.sprint.max_entries, 3, "被拒绝的修改不应生效")

    def test_已驳回的报名不算在已报人数里(self):
        make_registration(self.athlete, self.sprint, status="已驳回")
        self.assertSuccess(self.update(max_entries=1))
        self.sprint.refresh_from_db()
        self.assertEqual(self.sprint.max_entries, 1)

    def test_只改名称时不影响限报人数(self):
        make_registration(self.athlete, self.sprint)
        data = self.assertSuccess(self.update(name="男子 200 米", max_entries=3))
        self.assertEqual(data["max_entries"], 3)

    def test_PUT缺少必填项时400并指向该字段(self):
        for field in ("name", "group_name", "rank_rule", "unit", "max_entries"):
            payload = item_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.put(item_url(self.sprint), payload), field)

    def test_操作不存在的项目返回404(self):
        self.assertEnvelope(self.client.put(f"/api/v1/items/{MISSING_ID}", item_payload()), 404)


class EventItemDeleteTest(AdminApiTest):
    def test_删除没有报名的项目返回200(self):
        self.assertSuccess(self.client.delete(item_url(self.sprint)), 200, message="删除成功")
        self.assertFalse(EventItem.objects.filter(pk=self.sprint.pk).exists())

    def test_删除项目不影响所属赛事与其他项目(self):
        self.client.delete(item_url(self.sprint))
        self.assertEqual(self.event.items.count(), 2)

    def test_已有报名的项目不能删除(self):
        make_registration(self.athlete, self.sprint)
        body = self.assertEnvelope(
            self.client.delete(item_url(self.sprint)), 409, message="该项目已有报名，不能删除"
        )
        self.assertEqual(body["data"]["item_id"], self.sprint.pk)
        self.assertEqual(body["data"]["reason"], "该项目已有报名，不能删除")

    def test_被驳回的报名也算已有报名(self):
        make_registration(self.athlete, self.sprint, status="已驳回")
        self.assertEnvelope(self.client.delete(item_url(self.sprint)), 409)
        self.assertTrue(EventItem.objects.filter(pk=self.sprint.pk).exists())

    def test_删除其他项目时不会连带删除(self):
        make_registration(self.athlete, self.sprint)
        self.assertSuccess(self.client.delete(item_url(self.long_jump)), 200, message="删除成功")
        self.assertTrue(EventItem.objects.filter(pk=self.sprint.pk).exists())

    def test_操作不存在的项目返回404(self):
        self.assertEnvelope(self.client.delete(f"/api/v1/items/{MISSING_ID}"), 404)


class EventItemMethodTest(AdminApiTest):
    """方案 6.2：/items/{id} 只提供 PUT、DELETE；/events/{id}/items 只提供 POST"""

    def test_项目地址不支持GET与PATCH(self):
        # GET 不能带 item_payload()：其中的 format 会被 DRF 当成响应格式（?format=…），变成 404
        self.assertEnvelope(self.client.get(item_url(self.sprint)), 405)
        self.assertEnvelope(self.client.patch(item_url(self.sprint), item_payload()), 405)

    def test_新增项目的地址不支持GET与DELETE(self):
        for method in ("get", "delete"):
            with self.subTest(method=method):
                self.assertEnvelope(getattr(self.client, method)(items_url(self.event)), 405)


class EventItemPermissionTest(APITestCase, EnvelopeAssertions):
    """管理员、裁判、运动员各一人，一场赛事下设两个项目"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.judge = make_judge("judge01")
        cls.athlete = make_athlete("athlete01", student_no="20230001")
        cls.event = make_open_event("2026 年校秋季田径运动会")
        cls.item = EventItem.objects.create(
            event=cls.event,
            name="男子 100 米",
            group_name="男子组",
            rank_rule="asc",
            unit="秒",
            max_entries=3,
        )
        cls.spare = EventItem.objects.create(
            event=cls.event,
            name="男子跳远",
            group_name="男子组",
            rank_rule="desc",
            unit="米",
            max_entries=3,
        )

    def assertMaintainForbidden(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
        self.assertEnvelope(self.client.post(items_url(self.event), item_payload()), 403)
        self.assertEnvelope(self.client.put(item_url(self.item), item_payload()), 403)
        self.assertEnvelope(self.client.delete(item_url(self.item)), 403)
        self.assertEqual(self.event.items.count(), 2, "被拒绝的删除不应生效")

    def test_未登录不能维护比赛项目(self):
        self.assertEnvelope(
            self.client.post(items_url(self.event), item_payload()), 401, message="请先登录"
        )
        self.assertEnvelope(self.client.put(item_url(self.item), item_payload()), 401)
        self.assertEnvelope(self.client.delete(item_url(self.item)), 401)

    def test_裁判默认不能维护比赛项目(self):
        self.assertMaintainForbidden(self.judge)

    def test_运动员不能维护比赛项目(self):
        self.assertMaintainForbidden(self.athlete)

    def test_被授予赛事维护权限的裁判可以维护比赛项目(self):
        Role.objects.get(code="judge").permissions.add(Permission.objects.get(code="event.manage"))
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertSuccess(self.client.post(items_url(self.event), item_payload()), 201)
        self.assertSuccess(self.client.put(item_url(self.item), item_payload()))
        self.assertSuccess(self.client.delete(item_url(self.spare)), 200, message="删除成功")
