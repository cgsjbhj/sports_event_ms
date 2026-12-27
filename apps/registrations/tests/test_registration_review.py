"""F-10 报名审核与 F-11 我的报名。

GET /registrations、PATCH /registrations/{id}/review 需要 registration.review；
GET /registrations/my 需要 registration.submit。审核规则见 R-05。
"""

from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import (
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.events.tests.helpers import detail_url, make_item, make_open_event, make_registration
from apps.registrations.models import Registration
from apps.registrations.tests.helpers import (
    MISSING_ID,
    MY_REGISTRATIONS_URL,
    REGISTRATIONS_URL,
    client_as,
    review_url,
    submit_payload,
)

PENDING, APPROVED, REJECTED = Registration.Status.values
REVIEWED_MESSAGE = "该报名已审核，不能重复审核"
REMARK_MESSAGE = "驳回时必须填写审核意见"

REGISTRATION_KEYS = {
    "id",
    "reg_no",
    "status",
    "unit",
    "review_remark",
    "submitted_at",
    "reviewed_at",
    "event_id",
    "event_name",
    "item_id",
    "item_name",
    "group_name",
}
ADMIN_KEYS = REGISTRATION_KEYS | {"user", "reviewer_id", "reviewer_name"}
USER_KEYS = {"id", "username", "real_name", "student_no", "phone", "unit"}

NAMES = ["张伟", "李娜", "王芳", "刘洋", "陈静", "杨帆", "赵磊", "黄敏", "周杰", "吴倩"]


class RegistrationApiTest(APITestCase, EnvelopeAssertions):
    """self.client 以管理员身份调用，self.athlete_client 以 athlete01 的身份调用。

    数据集：管理员、裁判各 1 人，运动员 10 人（athlete01 至 athlete10，姓名见 NAMES）；
    两场正在报名的赛事，秋季运动会下设 100 米、200 米，冬季长跑赛下设 5 公里。共 12 条报名：
      秋季运动会·100 米：待审核 3 条（01、02、03）、已通过 2 条（04、05）、已驳回 1 条（06）
      秋季运动会·200 米：待审核 2 条（01、07）、已通过 1 条（08）
      冬季长跑赛·5 公里：待审核 2 条（09、10）、已驳回 1 条（01）
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.judge = make_judge("judge01", real_name="李裁判")
        cls.athletes = [
            make_athlete(
                f"athlete{i + 1:02d}",
                real_name=NAMES[i],
                student_no=f"2023{i + 1:04d}",
                unit="信息工程学院",
                phone=f"1380000{i:04d}",
            )
            for i in range(10)
        ]
        cls.meet = make_open_event("2026 年校秋季田径运动会")
        cls.sprint = make_item(cls.meet, "男子 100 米", max_entries=100)
        cls.double = make_item(cls.meet, "男子 200 米", max_entries=100)
        cls.winter_run = make_open_event("2026 年校园冬季长跑赛", start=20)
        cls.five_k = make_item(cls.winter_run, "男子 5 公里", max_entries=100)
        first, *rest = cls.athletes
        cls.pending_sprints = [make_registration(first, cls.sprint)]
        cls.pending_sprints += [make_registration(rest[i], cls.sprint) for i in (0, 1)]
        cls.approved_sprints = [
            make_registration(
                rest[i], cls.sprint, status=APPROVED, reviewer=cls.admin, remark="通过"
            )
            for i in (2, 3)
        ]
        cls.rejected_sprint = make_registration(
            rest[4], cls.sprint, status=REJECTED, reviewer=cls.admin, remark="不符合参赛条件"
        )
        cls.pending_double = make_registration(first, cls.double)
        make_registration(rest[5], cls.double)
        make_registration(rest[6], cls.double, status=APPROVED, reviewer=cls.admin, remark="通过")
        make_registration(rest[7], cls.five_k)
        make_registration(rest[8], cls.five_k)
        cls.rejected_five_k = make_registration(
            first,
            cls.five_k,
            status=REJECTED,
            reviewer=cls.admin,
            remark="超出每人限报 2 个单项",
        )

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        self.athlete_client = client_as(self.athletes[0])

    def rows(self, **params):
        """管理员视角的全部报名（不分页），可带筛选条件"""
        return self.assertSuccess(self.client.get(REGISTRATIONS_URL, {"page_size": 100, **params}))[
            "results"
        ]

    def row_of(self, registration):
        return next(row for row in self.rows() if row["id"] == registration.pk)


class RegistrationListTest(RegistrationApiTest):
    def test_报名列表返回分页信息(self):
        data = self.assertSuccess(self.client.get(REGISTRATIONS_URL))
        self.assertEqual(set(data), {"count", "next", "previous", "results"})
        self.assertEqual(data["count"], 12)
        self.assertEqual(len(data["results"]), 10, "默认每页 10 条")
        self.assertEqual(data["next"], "/api/v1/registrations?page=2")

    def test_第二页返回剩余的报名(self):
        data = self.assertSuccess(self.client.get(REGISTRATIONS_URL, {"page": 2}))
        self.assertEqual(len(data["results"]), 2)
        self.assertIsNone(data["next"])
        self.assertEqual(data["previous"], "/api/v1/registrations")

    def test_管理员看到的报名含约定的字段(self):
        rows = self.rows()
        self.assertEqual(len(rows), 12)
        for row in rows:
            self.assertEqual(set(row), ADMIN_KEYS, f"报名 {row.get('reg_no')} 的字段不符合约定")
            self.assertEqual(set(row["user"]), USER_KEYS)

    def test_待审核报名的字段取值(self):
        registration = self.pending_sprints[0]
        row = self.row_of(registration)
        self.assertEqual(row["reg_no"], registration.reg_no)
        self.assertEqual(row["status"], PENDING)
        self.assertEqual(row["unit"], "信息工程学院")
        self.assertIsNone(row["review_remark"])
        self.assertIsNone(row["reviewed_at"])
        self.assertIsNone(row["reviewer_id"])
        self.assertIsNone(row["reviewer_name"])
        self.assertEqual(
            row["submitted_at"], timezone.localtime(registration.submitted_at).isoformat()
        )
        self.assertEqual(row["event_id"], self.meet.pk)
        self.assertEqual(row["event_name"], "2026 年校秋季田径运动会")
        self.assertEqual(row["item_id"], self.sprint.pk)
        self.assertEqual(row["item_name"], "男子 100 米")
        self.assertEqual(row["group_name"], "男子组")

    def test_待审核报名带报名人的账号信息(self):
        user = self.row_of(self.pending_sprints[0])["user"]
        self.assertEqual(user["username"], "athlete01")
        self.assertEqual(user["real_name"], "张伟")
        self.assertEqual(user["student_no"], "20230001")
        self.assertEqual(user["phone"], "13800000000")
        self.assertEqual(user["unit"], "信息工程学院")

    def test_已审核报名带审核人与审核意见(self):
        row = self.row_of(self.rejected_sprint)
        self.assertEqual(row["status"], REJECTED)
        self.assertEqual(row["review_remark"], "不符合参赛条件")
        self.assertEqual(row["reviewer_id"], self.admin.pk)
        self.assertEqual(row["reviewer_name"], "系统管理员")
        self.assertIsNotNone(row["reviewed_at"])

    def test_列表按提交时间倒序(self):
        timestamps = [row["submitted_at"] for row in self.rows()]
        self.assertEqual(timestamps, sorted(timestamps, reverse=True))

    def test_按赛事筛选(self):
        rows = self.rows(event_id=self.winter_run.pk)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["event_id"] == self.winter_run.pk for row in rows))

    def test_按项目筛选(self):
        rows = self.rows(item_id=self.double.pk)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["item_id"] == self.double.pk for row in rows))

    def test_按状态筛选(self):
        for status, count in ((PENDING, 7), (APPROVED, 3), (REJECTED, 2)):
            with self.subTest(status=status):
                rows = self.rows(status=status)
                self.assertEqual(len(rows), count)
                self.assertTrue(all(row["status"] == status for row in rows))

    def test_按姓名关键字筛选(self):
        rows = self.rows(keyword="张")
        self.assertEqual(len(rows), 3, "张伟（athlete01）共 3 条报名")
        self.assertTrue(all(row["user"]["real_name"] == "张伟" for row in rows))

    def test_按学号关键字筛选(self):
        rows = self.rows(keyword="20230004")
        self.assertEqual([row["user"]["username"] for row in rows], ["athlete04"])

    def test_按报名编号关键字筛选(self):
        registration = self.pending_sprints[1]
        rows = self.rows(keyword=registration.reg_no[-4:])
        self.assertEqual([row["reg_no"] for row in rows], [registration.reg_no])

    def test_赛事与状态一起筛选(self):
        rows = self.rows(event_id=self.meet.pk, status=PENDING)
        self.assertEqual(len(rows), 5, "秋季运动会的待审核：100 米 3 条、200 米 2 条")

    def test_项目与状态一起筛选(self):
        rows = self.rows(item_id=self.sprint.pk, status=APPROVED)
        self.assertEqual({row["id"] for row in rows}, {reg.pk for reg in self.approved_sprints})

    def test_没有符合条件的报名时返回空列表(self):
        data = self.assertSuccess(self.client.get(REGISTRATIONS_URL, {"keyword": "查无此人"}))
        self.assertEqual(data["results"], [])
        self.assertEqual(data["count"], 0)

    def test_筛选值为空串时按不筛选处理(self):
        data = self.assertSuccess(self.client.get(REGISTRATIONS_URL, {"status": "", "keyword": ""}))
        self.assertEqual(data["count"], 12)

    def test_非法的筛选值返回400并指向该字段(self):
        for params in (
            {"event_id": "abc"},
            {"event_id": 0},
            {"item_id": -1},
            {"status": "全部通过"},
            {"keyword": "关" * 51},
        ):
            with self.subTest(params=params):
                self.assertFieldError(
                    self.client.get(REGISTRATIONS_URL, params), next(iter(params))
                )


class MyRegistrationListTest(RegistrationApiTest):
    def mine(self, client=None):
        return self.assertSuccess((client or self.athlete_client).get(MY_REGISTRATIONS_URL))

    def test_我的报名只返回本人的报名(self):
        data = self.mine()
        self.assertEqual(
            data["count"], 3, "athlete01：100 米、200 米各 1 条待审核，5 公里 1 条已驳回"
        )
        self.assertEqual(
            {row["reg_no"] for row in data["results"]},
            {
                self.pending_sprints[0].reg_no,
                self.pending_double.reg_no,
                self.rejected_five_k.reg_no,
            },
        )

    def test_我的报名不含他人的信息(self):
        for row in self.mine()["results"]:
            self.assertEqual(set(row), REGISTRATION_KEYS, "运动员本人不需要看到账号信息与审核人")

    def test_我的报名带赛事与项目名称(self):
        row = next(row for row in self.mine()["results"] if row["id"] == self.rejected_five_k.pk)
        self.assertEqual(row["event_name"], "2026 年校园冬季长跑赛")
        self.assertEqual(row["item_name"], "男子 5 公里")
        self.assertEqual(row["group_name"], "男子组")
        self.assertEqual(row["unit"], "信息工程学院")

    def test_我的报名能看到审核结果与意见(self):
        row = next(row for row in self.mine()["results"] if row["id"] == self.rejected_five_k.pk)
        self.assertEqual(row["status"], REJECTED)
        self.assertEqual(row["review_remark"], "超出每人限报 2 个单项")
        self.assertIsNotNone(row["reviewed_at"])

    def test_我的报名按提交时间倒序(self):
        timestamps = [row["submitted_at"] for row in self.mine()["results"]]
        self.assertEqual(timestamps, sorted(timestamps, reverse=True))

    def test_还没有报名时返回空列表(self):
        client = client_as(make_athlete("athlete11", student_no="20230011"))
        data = self.mine(client)
        self.assertEqual(data["results"], [])
        self.assertEqual(data["count"], 0)

    def test_未登录不能查看我的报名(self):
        self.assertEnvelope(APIClient().get(MY_REGISTRATIONS_URL), 401, message="请先登录")

    def test_裁判默认不能查看我的报名(self):
        self.assertEnvelope(client_as(self.judge).get(MY_REGISTRATIONS_URL), 403)


class ReviewTest(RegistrationApiTest):
    def review(self, registration, **payload):
        return self.client.patch(review_url(registration.pk), payload)

    def test_通过报名(self):
        registration = self.pending_sprints[0]
        data = self.assertSuccess(self.review(registration, approved=True, remark="通过"))
        self.assertEqual(data["status"], APPROVED)
        self.assertEqual(data["review_remark"], "通过")
        self.assertEqual(data["reviewer_id"], self.admin.pk)
        self.assertEqual(data["reviewer_name"], "系统管理员")
        self.assertIsNotNone(data["reviewed_at"])
        registration.refresh_from_db()
        self.assertEqual(registration.status, APPROVED)
        self.assertEqual(registration.reviewer, self.admin)
        self.assertIsNotNone(registration.reviewed_at)

    def test_通过时意见可以留空(self):
        data = self.assertSuccess(self.review(self.pending_sprints[0], approved=True), 200)
        self.assertEqual(data["status"], APPROVED)
        self.assertIsNone(data["review_remark"])

    def test_驳回报名(self):
        registration = self.pending_sprints[0]
        data = self.assertSuccess(
            self.review(registration, approved=False, remark="不符合参赛条件")
        )
        self.assertEqual(data["status"], REJECTED)
        self.assertEqual(data["review_remark"], "不符合参赛条件")
        self.assertEqual(data["reviewer_id"], self.admin.pk)
        registration.refresh_from_db()
        self.assertEqual(registration.status, REJECTED)

    def test_驳回时必须填写审核意见(self):
        registration = self.pending_sprints[0]
        for payload in (
            {"approved": False},
            {"approved": False, "remark": ""},
            {"approved": False, "remark": "   "},
        ):
            with self.subTest(payload=payload):
                body = self.assertFieldError(self.review(registration, **payload), "remark")
                self.assertEqual(body["data"]["remark"], [REMARK_MESSAGE])
        registration.refresh_from_db()
        self.assertEqual(registration.status, PENDING, "校验不通过时不应改动报名")

    def test_驳回提示里带上字段的中文名(self):
        body = self.assertFieldError(self.review(self.pending_sprints[0], approved=False), "remark")
        self.assertEqual(body["message"], f"审核意见：{REMARK_MESSAGE}")

    def test_意见两端的空白被去掉(self):
        data = self.assertSuccess(
            self.review(self.pending_sprints[0], approved=False, remark="  不符合参赛条件 ")
        )
        self.assertEqual(data["review_remark"], "不符合参赛条件")

    def test_意见超过200字时400并指向remark(self):
        self.assertFieldError(
            self.review(self.pending_sprints[0], approved=True, remark="见" * 201), "remark"
        )

    def test_缺少approved时400并指向approved(self):
        self.assertFieldError(self.review(self.pending_sprints[0], remark="通过"), "approved")

    def test_approved不是布尔值时400并指向approved(self):
        # DRF 的布尔字段接受 yes / no / on / off 这些写法，这里用的是不在其列的取值
        for value in ("同意", 2, [], {}):
            with self.subTest(approved=value):
                self.assertFieldError(
                    self.review(self.pending_sprints[0], approved=value), "approved"
                )

    def test_approved写成yes或no也按布尔值处理(self):
        self.assertSuccess(self.review(self.pending_sprints[0], approved="yes"), 200)
        self.assertSuccess(
            self.review(self.pending_sprints[1], approved="no", remark="不符合参赛条件"), 200
        )

    def test_已通过的报名不能再次审核(self):
        registration = self.approved_sprints[0]
        body = self.assertEnvelope(
            self.review(registration, approved=False, remark="改判"), 409, message=REVIEWED_MESSAGE
        )
        self.assertEqual(body["data"]["registration_id"], registration.pk)
        self.assertEqual(body["data"]["reason"], REVIEWED_MESSAGE)
        registration.refresh_from_db()
        self.assertEqual(registration.status, APPROVED)
        self.assertEqual(registration.review_remark, "通过")

    def test_已驳回的报名不能改判为通过(self):
        registration = self.rejected_sprint
        self.assertEnvelope(self.review(registration, approved=True), 409, message=REVIEWED_MESSAGE)
        registration.refresh_from_db()
        self.assertEqual(registration.status, REJECTED)

    def test_审核不存在的报名返回404(self):
        self.assertEnvelope(self.client.patch(review_url(MISSING_ID), {"approved": True}), 404)

    def sprint_registered(self):
        """100 米项目的已报人数（公开的赛事详情里就能看到）"""
        detail = self.assertSuccess(self.client.get(detail_url(self.meet)))
        return detail["items"][0]["registered"]

    def test_审核通过后仍占名额而驳回后释放名额(self):
        self.assertEqual(self.sprint_registered(), 5, "100 米：待审核 3 + 已通过 2")
        self.review(self.approved_sprints[0], approved=False, remark="改判")  # 已审核的不能改判
        self.assertEqual(self.sprint_registered(), 5)
        self.review(self.pending_sprints[0], approved=True)
        self.assertEqual(self.sprint_registered(), 5, "通过不改变占名额的条数")
        self.review(self.pending_sprints[1], approved=False, remark="不符合参赛条件")
        self.assertEqual(self.sprint_registered(), 4, "驳回后释放名额")

    def test_驳回后运动员可以重新报名(self):
        registration = self.pending_sprints[0]
        self.assertSuccess(self.review(registration, approved=False, remark="学号与姓名对不上"))
        response = self.athlete_client.post(REGISTRATIONS_URL, submit_payload([self.sprint]))
        self.assertSuccess(response, 201)
        self.assertEqual(self.sprint.registrations.filter(user=self.athletes[0]).count(), 2)


class RegistrationMethodTest(RegistrationApiTest):
    def test_方案没有定义的报名详情地址返回404(self):
        self.assertEnvelope(
            self.client.get(f"{REGISTRATIONS_URL}/{self.pending_sprints[0].pk}"), 404
        )
        self.assertEnvelope(
            self.client.patch(f"{REGISTRATIONS_URL}/{self.pending_sprints[0].pk}", {}), 404
        )

    def test_审核地址只提供PATCH(self):
        for method in ("get", "put", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(review_url(self.pending_sprints[0].pk), {})
                self.assertEnvelope(response, 405)

    def test_集合地址只提供GET与POST(self):
        self.assertEnvelope(self.client.put(REGISTRATIONS_URL, {}), 405)
        self.assertEnvelope(self.client.delete(REGISTRATIONS_URL), 405)

    def test_我的报名地址只提供GET(self):
        self.assertEnvelope(
            self.athlete_client.post(MY_REGISTRATIONS_URL, submit_payload([self.sprint])), 405
        )
        self.assertEnvelope(self.athlete_client.put(MY_REGISTRATIONS_URL, {}), 405)

    def test_路径带末尾斜杠时返回404(self):
        self.assertEnvelope(self.client.get(f"{MY_REGISTRATIONS_URL}/"), 404)


class RegistrationPermissionTest(RegistrationApiTest):
    def grant(self, role_code, code):
        Role.objects.get(code=role_code).permissions.add(Permission.objects.get(code=code))

    def test_未登录不能查看报名列表与审核(self):
        anonymous = APIClient()
        self.assertEnvelope(anonymous.get(REGISTRATIONS_URL), 401, message="请先登录")
        self.assertEnvelope(
            anonymous.patch(review_url(self.pending_sprints[0].pk), {"approved": True}), 401
        )

    def assertReviewForbidden(self, client):
        self.assertEnvelope(client.get(REGISTRATIONS_URL), 403)
        self.assertEnvelope(
            client.patch(review_url(self.pending_sprints[0].pk), {"approved": True}), 403
        )
        self.pending_sprints[0].refresh_from_db()
        self.assertEqual(self.pending_sprints[0].status, PENDING, "被拒绝的审核不应生效")

    def test_运动员不能查看报名列表与审核(self):
        self.assertReviewForbidden(self.athlete_client)

    def test_裁判默认不能查看报名列表与审核(self):
        self.assertReviewForbidden(client_as(self.judge))

    def test_被授予报名审核权限的裁判可以查看与审核但不能提交报名(self):
        self.grant("judge", "registration.review")
        client = client_as(self.judge)
        self.assertSuccess(client.get(REGISTRATIONS_URL))
        data = self.assertSuccess(
            client.patch(review_url(self.pending_sprints[0].pk), {"approved": True})
        )
        self.assertEqual(data["status"], APPROVED)
        self.assertEqual(data["reviewer_name"], "李裁判")
        self.assertEnvelope(client.post(REGISTRATIONS_URL, submit_payload([self.double])), 403)
        self.assertEnvelope(client.get(MY_REGISTRATIONS_URL), 403)

    def test_权限被收回后下一次请求即被拒绝(self):
        role = Role.objects.get(code="judge")
        permission = Permission.objects.get(code="registration.review")
        role.permissions.add(permission)
        client = client_as(self.judge)
        self.assertSuccess(client.get(REGISTRATIONS_URL))
        role.permissions.remove(permission)
        self.assertReviewForbidden(client)
