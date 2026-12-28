"""F-21 公告浏览：GET /notices、GET /notices/{id}。

公开接口，不需要登录；只给出已发布的公告（规则 R-10）。
"""

from rest_framework.test import APITestCase

from apps.accounts.tests.helpers import EnvelopeAssertions, make_admin
from apps.events.tests.helpers import make_event
from apps.notices.models import Notice
from apps.notices.tests.helpers import (
    DEFAULT_CONTENT,
    MISSING_ID,
    MULTILINE_CONTENT,
    NOTICES_URL,
    detail_url,
    iso,
    make_notice,
    titles,
)

DRAFT = Notice.Status.DRAFT
NOTICE_KEYS = {
    "id",
    "title",
    "event_id",
    "event_name",
    "is_top",
    "status",
    "published_at",
    "created_at",
}


class NoticeListTest(APITestCase, EnvelopeAssertions):
    """不登录调用。

    数据集按「最早 → 最新 → 草稿 → 置顶 → 置顶的草稿 → 较早」的顺序创建，主键顺序与期望顺序不同。
    已发布 4 条：置顶的旧公告、最新、较早、最早；另有草稿 2 条，其中 1 条置顶。
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.event = make_event("2026 年校秋季田径运动会")
        cls.oldest = make_notice(
            "运动会期间场地开放与安全须知", published_at=-72, created_by=cls.admin
        )
        cls.latest = make_notice("冬季长跑赛报名截止提醒", published_at=-1, created_by=cls.admin)
        cls.draft = make_notice("11 月 15 日决赛赛程安排", status=DRAFT, created_by=cls.admin)
        cls.top = make_notice(
            "关于运动会部分项目比赛时间调整的通知",
            is_top=1,
            published_at=-120,
            event=cls.event,
            created_by=cls.admin,
        )
        make_notice("新增竞赛规程", status=DRAFT, is_top=1, created_by=cls.admin)
        cls.older = make_notice("乒乓球赛成绩公示", published_at=-25, created_by=cls.admin)

    def test_不登录也能浏览公告列表(self):
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(data["count"], 4)

    def test_带着无效的Token也能浏览(self):
        # 公开接口不解析 Token，Token 过期的访客不会被弹到登录页
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(data["count"], 4)

    def test_data含count_next_previous_results(self):
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(
            set(data), {"count", "next", "previous", "results"}, "分页 data 的键应符合方案 6.1 节"
        )

    def test_公告项含约定的字段(self):
        notice = self.assertSuccess(self.client.get(NOTICES_URL))["results"][0]
        self.assertEqual(set(notice), NOTICE_KEYS, "公告项的字段不符合约定")

    def test_置顶的在前其余按发布时间倒序(self):
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(
            titles(data),
            [
                "关于运动会部分项目比赛时间调整的通知",
                "冬季长跑赛报名截止提醒",
                "乒乓球赛成绩公示",
                "运动会期间场地开放与安全须知",
            ],
            "置顶的在前（哪怕发布得最早），其余按发布时间倒序",
        )

    def test_草稿不出现在公开列表里(self):
        names = titles(self.assertSuccess(self.client.get(NOTICES_URL)))
        self.assertNotIn("11 月 15 日决赛赛程安排", names)
        self.assertNotIn("新增竞赛规程", names, "置顶的草稿同样不对外")

    def test_公告项的字段取值(self):
        top, latest, older, oldest = self.assertSuccess(self.client.get(NOTICES_URL))["results"]
        self.assertEqual(top["id"], self.top.pk)
        self.assertEqual(top["title"], "关于运动会部分项目比赛时间调整的通知")
        self.assertEqual(top["status"], "已发布")
        self.assertEqual(top["is_top"], 1)
        self.assertEqual(top["published_at"], iso(self.top.published_at))
        self.assertEqual(top["created_at"], iso(self.top.created_at))
        for notice, source in ((latest, self.latest), (older, self.older), (oldest, self.oldest)):
            self.assertEqual(notice["id"], source.pk)
            self.assertEqual(notice["is_top"], 0)
            self.assertEqual(notice["status"], "已发布")
            self.assertEqual(notice["published_at"], iso(source.published_at))

    def test_关联赛事的公告带赛事编号与名称(self):
        top = self.assertSuccess(self.client.get(NOTICES_URL))["results"][0]
        self.assertEqual(top["event_id"], self.event.pk)
        self.assertEqual(top["event_name"], "2026 年校秋季田径运动会")

    def test_不关联赛事的公告两项为空(self):
        latest = self.assertSuccess(self.client.get(NOTICES_URL))["results"][1]
        self.assertIsNone(latest["event_id"])
        self.assertIsNone(latest["event_name"])

    def test_列表不逐条查询赛事(self):
        """一条计数、一条取页；关联赛事随公告一起取出"""
        with self.assertNumQueries(2):
            self.client.get(NOTICES_URL)

    def test_scope为空串时按不筛选处理(self):
        data = self.assertSuccess(self.client.get(NOTICES_URL, {"scope": ""}))
        self.assertEqual(data["count"], 4)

    def test_scope为all且未登录时返回401(self):
        self.assertEnvelope(self.client.get(NOTICES_URL, {"scope": "all"}), 401, message="请先登录")

    def test_非法scope值返回400并指向scope(self):
        self.assertFieldError(self.client.get(NOTICES_URL, {"scope": "mine"}), "scope")


class NoticePagingTest(APITestCase, EnvelopeAssertions):
    """不登录调用。数据集：已发布的公告 12 条，编号越大的发布得越早"""

    @classmethod
    def setUpTestData(cls):
        admin = make_admin("admin")
        for index in range(1, 13):
            make_notice(f"公告 {index:02d}", published_at=-index, created_by=admin)

    def page(self, params=""):
        return self.assertSuccess(self.client.get(f"{NOTICES_URL}{params}"))

    def test_默认每页10条(self):
        data = self.page()
        self.assertEqual(len(data["results"]), 10)
        self.assertEqual(data["count"], 12)

    def test_翻页按发布时间倒序接着排(self):
        first = self.page()["results"]
        second = self.page("?page=2")["results"]
        self.assertEqual(
            [notice["title"] for notice in first + second], [f"公告 {i:02d}" for i in range(1, 13)]
        )

    def test_page_size改变每页条数且翻页链接保留它(self):
        data = self.page("?page_size=5")
        self.assertEqual(len(data["results"]), 5)
        self.assertEqual(data["next"], "/api/v1/notices?page=2&page_size=5")
        self.assertIsNone(data["previous"])
        second = self.page("?page=2&page_size=5")
        self.assertEqual(second["previous"], "/api/v1/notices?page_size=5")
        third = self.page("?page=3&page_size=5")
        self.assertEqual(len(third["results"]), 2)
        self.assertIsNone(third["next"])

    def test_页码超出范围返回404(self):
        self.assertEnvelope(self.client.get(NOTICES_URL, {"page": 99}), 404)


class EmptyNoticeListTest(APITestCase, EnvelopeAssertions):
    """还没有任何公告"""

    def test_列表为空且count为0(self):
        data = self.assertSuccess(self.client.get(NOTICES_URL))
        self.assertEqual(data["results"], [])
        self.assertEqual(data["count"], 0)
        self.assertIsNone(data["next"])


class NoticeDetailTest(APITestCase, EnvelopeAssertions):
    """不登录调用。数据集：已发布、草稿各一条"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.event = make_event("2026 年校秋季田径运动会")
        cls.published = make_notice(
            "关于运动会部分项目比赛时间调整的通知", event=cls.event, created_by=cls.admin
        )
        cls.draft = make_notice("11 月 15 日决赛赛程安排", status=DRAFT, created_by=cls.admin)

    def test_详情含列表的全部字段与另外三个(self):
        data = self.assertSuccess(self.client.get(detail_url(self.published)))
        self.assertEqual(set(data), NOTICE_KEYS | {"content", "updated_at", "publisher_name"})

    def test_详情的基本字段(self):
        notice = self.published
        data = self.assertSuccess(self.client.get(detail_url(notice)))
        self.assertEqual(data["id"], notice.pk)
        self.assertEqual(data["title"], "关于运动会部分项目比赛时间调整的通知")
        self.assertEqual(data["content"], DEFAULT_CONTENT)
        self.assertEqual(data["status"], "已发布")
        self.assertEqual(data["is_top"], 0)
        self.assertEqual(data["event_id"], self.event.pk)
        self.assertEqual(data["event_name"], "2026 年校秋季田径运动会")
        self.assertEqual(data["published_at"], iso(notice.published_at))
        self.assertEqual(data["created_at"], iso(notice.created_at))
        self.assertEqual(data["updated_at"], iso(notice.updated_at))
        self.assertEqual(data["publisher_name"], "测试admin")

    def test_正文里的换行原样返回(self):
        notice = make_notice("多行公告", content=MULTILINE_CONTENT, created_by=self.admin)
        data = self.assertSuccess(self.client.get(detail_url(notice)))
        self.assertEqual(data["content"], MULTILINE_CONTENT)

    def test_详情不逐项再查数据库(self):
        """关联赛事与发布人随公告一起取出"""
        with self.assertNumQueries(1):
            self.client.get(detail_url(self.published))

    def test_草稿不登录看不到按不存在返回(self):
        self.assertEnvelope(self.client.get(detail_url(self.draft)), 404)

    def test_公告不存在返回404(self):
        self.assertEnvelope(self.client.get(f"{NOTICES_URL}/{MISSING_ID}"), 404)

    def test_主键不是整数时返回404(self):
        self.assertEnvelope(self.client.get(f"{NOTICES_URL}/abc"), 404)

    def test_路径带末尾斜杠时返回404(self):
        self.assertEnvelope(self.client.get(f"{detail_url(self.published)}/"), 404)
