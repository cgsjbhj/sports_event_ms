"""F-20 公告发布 / 修改 / 删除（需要 notice.manage）：/api/v1/notices 的 POST、PUT、DELETE，
以及公告管理页连草稿一起取的 scope=all。发布时间何时记下、何时不变，在这里经接口验证。
"""

from django.db import connection
from django.http import Http404
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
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
from apps.events.tests.helpers import make_event
from apps.notices.models import Notice
from apps.notices.services import NoticeService
from apps.notices.tests.helpers import (
    MISSING_ID,
    MULTILINE_CONTENT,
    NOTICES_URL,
    AdminApiTest,
    detail_url,
    iso,
    make_notice,
    notice_payload,
    titles,
)

DRAFT = Notice.Status.DRAFT
PUBLISHED = Notice.Status.PUBLISHED


class NoticeCreateTest(AdminApiTest):
    def create(self, **overrides):
        return self.client.post(NOTICES_URL, notice_payload(**overrides))

    def test_发布公告返回201(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertEqual(data["title"], "关于运动会部分项目比赛时间调整的通知")
        self.assertTrue(Notice.objects.filter(pk=data["id"]).exists())

    def test_响应是公告详情(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertEqual(data["content"], notice_payload()["content"], "新增后的响应应与详情一致")

    def test_发布时记下发布时间(self):
        before = timezone.now()
        data = self.assertSuccess(self.create(), 201)
        after = timezone.now()
        self.assertEqual(data["status"], PUBLISHED)
        published_at = Notice.objects.get(pk=data["id"]).published_at
        self.assertGreaterEqual(published_at, before)
        self.assertLessEqual(published_at, after)

    def test_不传状态时默认为草稿(self):
        payload = notice_payload()
        del payload["status"]
        data = self.assertSuccess(self.client.post(NOTICES_URL, payload), 201)
        self.assertEqual(data["status"], DRAFT)
        self.assertIsNone(data["published_at"])

    def test_保存草稿时没有发布时间(self):
        data = self.assertSuccess(self.create(status=DRAFT), 201)
        self.assertEqual(data["status"], DRAFT)
        self.assertIsNone(data["published_at"])
        self.assertIsNone(Notice.objects.get(pk=data["id"]).published_at)

    def test_发布人是当前管理员(self):
        data = self.assertSuccess(self.create(), 201)
        self.assertEqual(data["publisher_name"], "系统管理员")
        self.assertEqual(Notice.objects.get(pk=data["id"]).created_by, self.admin)

    def test_可以关联赛事(self):
        data = self.assertSuccess(self.create(event_id=self.event.pk), 201)
        self.assertEqual(data["event_id"], self.event.pk)
        self.assertEqual(data["event_name"], "2026 年校秋季田径运动会")
        self.assertEqual(Notice.objects.get(pk=data["id"]).event, self.event)

    def test_不关联赛事时保存为NULL(self):
        for omit in (False, True):
            with self.subTest(msg="不传" if omit else "传null"):
                payload = notice_payload(event_id=None)
                if omit:
                    del payload["event_id"]
                data = self.assertSuccess(self.client.post(NOTICES_URL, payload), 201)
                self.assertIsNone(data["event_id"])
                self.assertIsNone(data["event_name"])
                self.assertIsNone(Notice.objects.get(pk=data["id"]).event)

    def test_置顶(self):
        data = self.assertSuccess(self.create(is_top=True), 201)
        self.assertEqual(data["is_top"], 1)
        self.assertEqual(Notice.objects.get(pk=data["id"]).is_top, 1)

    def test_不传置顶时缺省为不置顶(self):
        payload = notice_payload()
        del payload["is_top"]
        data = self.assertSuccess(self.client.post(NOTICES_URL, payload), 201)
        self.assertEqual(data["is_top"], 0)

    def test_正文的换行原样入库(self):
        content = MULTILINE_CONTENT
        data = self.assertSuccess(self.create(content=content), 201)
        self.assertEqual(data["content"], content)
        self.assertEqual(Notice.objects.get(pk=data["id"]).content, content)

    def test_正文首尾的空白被去掉(self):
        data = self.assertSuccess(self.create(content="  \n特此通知。\n  "), 201)
        self.assertEqual(data["content"], "特此通知。")

    def test_标题首尾的空白被去掉(self):
        data = self.assertSuccess(self.create(title="  冬季长跑赛报名截止提醒  "), 201)
        self.assertEqual(data["title"], "冬季长跑赛报名截止提醒")

    def test_发布的公告公开可见而草稿不可见(self):
        published = self.assertSuccess(self.create(), 201)
        draft = self.assertSuccess(self.create(title="11 月 15 日决赛赛程安排", status=DRAFT), 201)
        # 不带 Token：按访客访问
        self.client.credentials()
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(titles(data), [published["title"]])
        self.assertSuccess(self.client.get(detail_url(published["id"])))
        self.assertEnvelope(self.client.get(detail_url(draft["id"])), 404)

    def test_标题只有空白时400并指向title(self):
        self.assertFieldError(self.create(title="   "), "title")

    def test_标题超过100字时400并指向title(self):
        self.assertFieldError(self.create(title="通" * 101), "title")

    def test_正文只有空白时400并指向content(self):
        self.assertFieldError(self.create(content=" \n "), "content")

    def test_正文超过5000字时400并指向content(self):
        self.assertFieldError(self.create(content="字" * 5001), "content")

    def test_缺少必填项时400并指向该字段(self):
        for field in ("title", "content"):
            payload = notice_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.post(NOTICES_URL, payload), field)

    def test_关联赛事不存在时400并指向event_id(self):
        self.assertFieldError(self.create(event_id=MISSING_ID), "event_id")

    def test_状态值非法时400并指向status(self):
        self.assertFieldError(self.create(status="已撤回"), "status")

    def test_置顶不是布尔值时400并指向is_top(self):
        self.assertFieldError(self.create(is_top="maybe"), "is_top")


class NoticeUpdateTest(AdminApiTest):
    """数据集：草稿、已发布的公告各一条，都不关联赛事"""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.draft = make_notice("11 月 15 日决赛赛程安排", status=DRAFT, created_by=cls.admin)
        cls.published = make_notice("冬季长跑赛报名截止提醒", created_by=cls.admin)

    def update(self, notice=None, **overrides):
        return self.client.put(detail_url(notice or self.draft), notice_payload(**overrides))

    def test_PUT修改草稿的标题与正文(self):
        data = self.assertSuccess(self.update(title="新标题", content="新的正文"))
        self.assertEqual(data["title"], "新标题")
        self.assertEqual(data["content"], "新的正文")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.title, "新标题")
        self.assertEqual(self.draft.content, "新的正文")

    def test_草稿发布后记下发布时间(self):
        self.assertIsNone(self.draft.published_at)
        before = timezone.now()
        data = self.assertSuccess(self.update(status=PUBLISHED))
        after = timezone.now()
        self.assertEqual(data["status"], PUBLISHED)
        self.assertIsNotNone(data["published_at"])
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, PUBLISHED)
        self.assertGreaterEqual(self.draft.published_at, before)
        self.assertLessEqual(self.draft.published_at, after)

    def test_草稿发布后出现在公开列表里(self):
        # 不带 Token：按访客访问
        self.client.credentials()
        before = titles(self.assertSuccess(self.client.get(NOTICES_URL)))
        self.assertEqual(before, ["冬季长跑赛报名截止提醒"])
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        self.assertSuccess(self.update(title="11 月 15 日决赛赛程安排", status=PUBLISHED))
        self.client.credentials()
        after = titles(self.assertSuccess(self.client.get(NOTICES_URL)))
        self.assertEqual(
            after, ["11 月 15 日决赛赛程安排", "冬季长跑赛报名截止提醒"], "刚发布的排在前面"
        )

    def test_已发布的公告改存为草稿时仍是已发布(self):
        data = self.assertSuccess(self.update(self.published, status=DRAFT))
        self.assertEqual(data["status"], PUBLISHED)
        self.published.refresh_from_db()
        self.assertEqual(self.published.status, PUBLISHED)

    def test_已发布的公告保存后发布时间不变(self):
        published_at = self.published.published_at
        data = self.assertSuccess(self.update(self.published, title="改了标题"))
        self.assertEqual(data["published_at"], iso(published_at))
        self.published.refresh_from_db()
        self.assertEqual(self.published.published_at, published_at)
        self.assertEqual(self.published.title, "改了标题")

    def test_草稿保存为草稿时仍没有发布时间(self):
        data = self.assertSuccess(self.update(status=DRAFT))
        self.assertEqual(data["status"], DRAFT)
        self.assertIsNone(data["published_at"])

    def test_不传状态时保持原状态(self):
        payload = notice_payload(title="改了标题")
        del payload["status"]
        for notice, status in ((self.published, PUBLISHED), (self.draft, DRAFT)):
            with self.subTest(msg=f"原状态 {status}"):
                data = self.assertSuccess(self.client.put(detail_url(notice), payload))
                self.assertEqual(data["status"], status)

    def test_把关联赛事改为不关联(self):
        self.published.event = self.event
        self.published.save()
        data = self.assertSuccess(self.update(self.published, event_id=None))
        self.assertIsNone(data["event_id"])
        self.assertIsNone(data["event_name"])
        self.published.refresh_from_db()
        self.assertIsNone(self.published.event)

    def test_修改不会改动发布人(self):
        other = make_admin("admin2", real_name="王海涛")
        notice = make_notice("另一位管理员发布的公告", created_by=other)
        data = self.assertSuccess(self.update(notice, title="系统管理员改的"))
        self.assertEqual(data["title"], "系统管理员改的")
        self.assertEqual(data["publisher_name"], "王海涛")
        notice.refresh_from_db()
        self.assertEqual(notice.created_by, other)

    def test_置顶与取消置顶(self):
        data = self.assertSuccess(self.update(self.published, is_top=True))
        self.assertEqual(data["is_top"], 1)
        data = self.assertSuccess(self.update(self.published, is_top=False))
        self.assertEqual(data["is_top"], 0)
        self.published.refresh_from_db()
        self.assertEqual(self.published.is_top, 0)

    def test_置顶的公告排在最新发布的公告前面(self):
        self.assertSuccess(self.update(self.published, title="冬季长跑赛报名截止提醒", is_top=True))
        make_notice("刚刚发布的公告", published_at=0, created_by=self.admin)
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(titles(data), ["冬季长跑赛报名截止提醒", "刚刚发布的公告"])

    def test_修改后最后修改时间更新(self):
        before = self.draft.updated_at
        data = self.assertSuccess(self.update(title="新标题"))
        self.draft.refresh_from_db()
        self.assertGreater(self.draft.updated_at, before)
        self.assertEqual(data["updated_at"], iso(self.draft.updated_at))

    def test_校验不通过时公告不被修改(self):
        self.assertFieldError(self.update(title="新标题", content="   "), "content")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.title, "11 月 15 日决赛赛程安排")

    def test_PUT缺少必填项时400并指向该字段(self):
        for field in ("title", "content"):
            payload = notice_payload()
            del payload[field]
            with self.subTest(field=field):
                self.assertFieldError(self.client.put(detail_url(self.draft), payload), field)

    def test_改成不存在的赛事时400并指向event_id(self):
        self.assertFieldError(self.update(event_id=MISSING_ID), "event_id")

    def test_操作不存在的公告返回404(self):
        self.assertEnvelope(self.client.put(f"{NOTICES_URL}/{MISSING_ID}", notice_payload()), 404)


class NoticeDeleteTest(AdminApiTest):
    """数据集：草稿、已发布的公告各一条"""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.draft = make_notice("11 月 15 日决赛赛程安排", status=DRAFT, created_by=cls.admin)
        cls.published = make_notice("冬季长跑赛报名截止提醒", created_by=cls.admin)

    def test_删除已发布的公告返回200(self):
        self.assertSuccess(self.client.delete(detail_url(self.published)), 200, message="删除成功")
        self.assertFalse(Notice.objects.filter(pk=self.published.pk).exists())

    def test_删除草稿(self):
        self.assertSuccess(self.client.delete(detail_url(self.draft)), 200, message="删除成功")
        self.assertFalse(Notice.objects.filter(pk=self.draft.pk).exists())

    def test_删除后公开列表与详情里都不再有它(self):
        self.client.delete(detail_url(self.published))
        # 不带 Token：按访客访问
        self.client.credentials()
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(data["count"], 0)
        self.assertEnvelope(self.client.get(detail_url(self.published)), 404)

    def test_操作不存在的公告返回404(self):
        self.assertEnvelope(self.client.delete(f"{NOTICES_URL}/{MISSING_ID}"), 404)


class NoticeManageListTest(APITestCase, EnvelopeAssertions):
    """公告管理页的列表：GET /notices?scope=all。以管理员身份调用。

    数据集按「最早 → 最新 → 草稿 → 置顶 → 置顶的草稿 → 较早」的顺序创建，主键顺序与期望顺序不同。
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        event = make_event("2026 年校秋季田径运动会")
        make_notice("运动会期间场地开放与安全须知", published_at=-72, created_by=cls.admin)
        make_notice("冬季长跑赛报名截止提醒", published_at=-1, created_by=cls.admin)
        make_notice("11 月 15 日决赛赛程安排", status=DRAFT, created_by=cls.admin)
        cls.top = make_notice(
            "关于运动会部分项目比赛时间调整的通知",
            is_top=1,
            published_at=-120,
            event=event,
            created_by=cls.admin,
        )
        make_notice("新增竞赛规程", status=DRAFT, is_top=1, created_by=cls.admin)
        make_notice("乒乓球赛成绩公示", published_at=-25, created_by=cls.admin)

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def list_all(self):
        return self.assertSuccess(self.client.get(NOTICES_URL, {"scope": "all"}))

    def test_scope_all时连同草稿一起返回(self):
        self.assertEqual(self.list_all()["count"], 6)

    def test_已发布的在前草稿排在最后(self):
        self.assertEqual(
            titles(self.list_all()),
            [
                "关于运动会部分项目比赛时间调整的通知",
                "冬季长跑赛报名截止提醒",
                "乒乓球赛成绩公示",
                "运动会期间场地开放与安全须知",
                "新增竞赛规程",
                "11 月 15 日决赛赛程安排",
            ],
            "已发布的在前（其中置顶的在前、再按发布时间倒序），草稿排在最后",
        )

    def test_不带scope时只有已发布的(self):
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(data["count"], 4)

    def test_置顶与状态的字段(self):
        results = self.list_all()["results"]
        self.assertEqual(results[0]["id"], self.top.pk)
        self.assertEqual(results[0]["is_top"], 1)
        self.assertEqual(results[0]["status"], PUBLISHED)
        self.assertEqual(results[-1]["status"], DRAFT)
        self.assertEqual(results[-1]["published_at"], None)

    def test_草稿的详情能取到(self):
        draft = Notice.objects.get(title="11 月 15 日决赛赛程安排")
        data = self.assertSuccess(self.client.get(detail_url(draft)))
        self.assertEqual(data["status"], DRAFT)

    def test_列表查询显式排序(self):
        """后台列表带了注解，须显式排序（带聚合注解后模型的默认排序不再进 SQL）。

        数据库沿索引返回的恰好是期望顺序，只比对返回顺序分辨不出来，所以直接断言 SQL。
        """
        with CaptureQueriesContext(connection) as captured:
            self.list_all()
        # 只看取页那一条；计数的那条不带注解
        rows = [
            query["sql"]
            for query in captured.captured_queries
            if "FROM `sports_notice`" in query["sql"] and "CASE WHEN" in query["sql"]
        ]
        self.assertEqual(len(rows), 1)
        ordering = rows[0][rows[0].index("ORDER BY") :]
        for fragment in (
            "`sports_notice`.`is_top` DESC",
            "`sports_notice`.`published_at` DESC",
            "`sports_notice`.`id` DESC",
        ):
            self.assertIn(fragment, ordering)


class StaleEventTest(APITestCase):
    """关联赛事在业务类拿到之后被删掉：加锁读按「赛事不存在」返回，不会存下指向已删赛事的公告"""

    def test_关联赛事已被删除时按不存在处理(self):
        admin = make_admin("admin")
        event = make_event("待删除的赛事")
        Event.objects.filter(pk=event.pk).delete()
        with self.assertRaises(Http404):
            NoticeService.create(
                admin, title="赛事通知", content="特此通知。", event=event, status=PUBLISHED
            )
        self.assertEqual(Notice.objects.count(), 0)


class NoticePermissionTest(APITestCase, EnvelopeAssertions):
    """管理员、裁判、运动员各一人；已发布与草稿的公告各一条"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.judge = make_judge("judge01", real_name="刘建国")
        cls.athlete = make_athlete("athlete01", student_no="20230001")
        cls.published = make_notice("冬季长跑赛报名截止提醒", created_by=cls.admin)
        cls.draft = make_notice("11 月 15 日决赛赛程安排", status=DRAFT, created_by=cls.admin)

    def grant(self, code):
        Role.objects.get(code="judge").permissions.add(Permission.objects.get(code=code))

    def revoke(self, code):
        Role.objects.get(code="judge").permissions.remove(Permission.objects.get(code=code))

    def assertManageForbidden(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
        self.assertEnvelope(self.client.post(NOTICES_URL, notice_payload()), 403)
        self.assertEnvelope(self.client.put(detail_url(self.draft), notice_payload()), 403)
        self.assertEnvelope(self.client.delete(detail_url(self.published)), 403)
        self.assertTrue(
            Notice.objects.filter(pk=self.published.pk).exists(), "被拒绝的删除不应生效"
        )

    def assertDraftHidden(self):
        # 草稿的详情按「不存在」返回，不向没有权限的用户透露内容
        self.assertEnvelope(self.client.get(detail_url(self.draft)), 404)

    def test_未登录不能新增修改删除(self):
        self.assertEnvelope(
            self.client.post(NOTICES_URL, notice_payload()), 401, message="请先登录"
        )
        self.assertEnvelope(self.client.put(detail_url(self.draft), notice_payload()), 401)
        self.assertEnvelope(self.client.delete(detail_url(self.published)), 401)
        self.assertTrue(Notice.objects.filter(pk=self.published.pk).exists())
        self.assertDraftHidden()

    def test_裁判默认不能管理公告(self):
        self.assertManageForbidden(self.judge)
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertDraftHidden()
        self.assertEnvelope(self.client.get(NOTICES_URL, {"scope": "all"}), 403)

    def test_运动员不能管理公告(self):
        self.assertManageForbidden(self.athlete)
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.assertDraftHidden()
        self.assertEnvelope(self.client.get(NOTICES_URL, {"scope": "all"}), 403)

    def test_被授予公告管理权限的裁判可以管理公告(self):
        self.grant("notice.manage")
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        created = self.assertSuccess(self.client.post(NOTICES_URL, notice_payload()), 201)
        self.assertEqual(created["publisher_name"], "刘建国")
        data = self.assertSuccess(
            self.client.put(detail_url(created["id"]), notice_payload(title="裁判修改的标题"))
        )
        self.assertEqual(data["title"], "裁判修改的标题")
        data = self.assertSuccess(self.client.get(NOTICES_URL, {"scope": "all"}))
        self.assertEqual(data["count"], 3)
        self.assertSuccess(self.client.get(detail_url(self.draft)))
        self.assertSuccess(self.client.delete(detail_url(created["id"])), 200, message="删除成功")

    def test_权限被收回后下一次请求即被拒绝(self):
        self.grant("notice.manage")
        self.revoke("notice.manage")
        self.assertManageForbidden(self.judge)

    def test_裁判与管理员也能浏览公开列表(self):
        for user in (self.judge, self.admin):
            with self.subTest(user=user.username):
                self.client.credentials(HTTP_AUTHORIZATION=bearer(user))
                data = self.assertSuccess(self.client.get(NOTICES_URL))
                self.assertEqual(titles(data), ["冬季长跑赛报名截止提醒"], "公开列表里只有已发布的")


class NoticeMethodTest(AdminApiTest):
    """/notices/{id} 只提供 GET、PUT、DELETE（方案 6.2 节）；/notices 只提供 GET、POST"""

    def test_详情不支持PATCH(self):
        notice = make_notice("冬季长跑赛报名截止提醒", created_by=self.admin)
        self.assertEnvelope(self.client.patch(detail_url(notice), {"title": "x"}), 405)

    def test_列表不支持PUT与DELETE(self):
        self.assertEnvelope(self.client.put(NOTICES_URL, notice_payload()), 405)
        self.assertEnvelope(self.client.delete(NOTICES_URL), 405)
