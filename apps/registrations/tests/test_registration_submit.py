"""F-09 提交报名（运动员身份，需要 registration.submit）：POST /api/v1/registrations。

规则 R-01（报名时间）、R-02（项目满员）、R-03（限报项数）、R-04（不可重复），以及报名编号的生成。
"""

from datetime import timedelta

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
from apps.common.exceptions import BusinessError
from apps.events.models import Event
from apps.events.tests.helpers import detail_url, make_event, make_item, make_registration
from apps.registrations.models import Registration
from apps.registrations.services import RegistrationService
from apps.registrations.tests.helpers import REGISTRATIONS_URL, AthleteApiTest, submit_payload

PENDING, APPROVED, REJECTED = Registration.Status.values
LIMIT = Registration.MAX_ITEMS_PER_EVENT
FULL_MESSAGE = "项目已满员"
LIMIT_MESSAGE = f"同一赛事每人最多报 {LIMIT} 个项目"
DUPLICATE_MESSAGE = "已报名该项目，不能重复报名"


class RegNoTest(AthleteApiTest):
    def today_prefix(self):
        return f"BM{timezone.localdate():%Y%m%d}"

    def test_报名编号是BM加提交日期加三位流水号(self):
        data = self.assertSuccess(self.submit(self.sprint), 201)
        self.assertEqual(data, {"reg_nos": [f"{self.today_prefix()}001"]})

    def test_一次提交多个项目时流水号依次递增(self):
        data = self.assertSuccess(self.submit([self.double, self.sprint]), 201)
        self.assertEqual(
            data["reg_nos"], [f"{self.today_prefix()}001", f"{self.today_prefix()}002"]
        )

    def test_流水号接着当天已有的编号往后排(self):
        prefix = self.today_prefix()
        make_registration(self.others[0], self.sprint, reg_no=f"{prefix}007")
        # 另一天的编号不参与比较
        make_registration(self.others[1], self.sprint, reg_no="BM20000101030")
        data = self.assertSuccess(self.submit(self.sprint), 201)
        self.assertEqual(data["reg_nos"], [f"{prefix}008"])

    def test_流水号超过999后位数自然增长(self):
        make_registration(self.others[0], self.sprint, reg_no=f"{self.today_prefix()}999")
        data = self.assertSuccess(self.submit(self.sprint), 201)
        self.assertEqual(data["reg_nos"], [f"{self.today_prefix()}1000"])

    def test_不同赛事共用同一天的流水(self):
        make_registration(self.others[0], self.other_item, reg_no=f"{self.today_prefix()}005")
        data = self.assertSuccess(self.submit(self.sprint), 201)
        self.assertEqual(data["reg_nos"], [f"{self.today_prefix()}006"])

    def test_编号在库里是唯一的(self):
        self.assertSuccess(self.submit([self.sprint, self.double]), 201)
        self.assertSuccess(self.submit(self.other_item), 201)
        numbers = list(Registration.objects.values_list("reg_no", flat=True))
        self.assertEqual(len(numbers), len(set(numbers)))


class SubmitTest(AthleteApiTest):
    def test_报一个项目返回201并生成一条待审核的报名(self):
        data = self.assertSuccess(self.submit(self.sprint), 201)
        registration = Registration.objects.get(reg_no=data["reg_nos"][0])
        self.assertEqual(registration.user, self.athlete)
        self.assertEqual(registration.item, self.sprint)
        self.assertEqual(registration.status, PENDING)
        self.assertIsNone(registration.unit)
        self.assertIsNone(registration.review_remark)
        self.assertIsNone(registration.reviewer)
        self.assertIsNone(registration.reviewed_at)
        self.assertIsNotNone(registration.submitted_at)

    def test_一次报两个项目按提交顺序生成两条记录(self):
        data = self.assertSuccess(self.submit([self.double, self.sprint]), 201)
        first, second = (Registration.objects.get(reg_no=no) for no in data["reg_nos"])
        self.assertEqual(first.item, self.double)
        self.assertEqual(second.item, self.sprint)

    def test_提交后项目的已报人数增加(self):
        self.assertSuccess(self.submit(self.sprint), 201)
        detail = self.assertSuccess(self.client.get(detail_url(self.event)))
        registered = {item["id"]: item["registered"] for item in detail["items"]}
        self.assertEqual(registered[self.sprint.pk], 1)
        self.assertEqual(registered[self.double.pk], 0)

    def test_单位记在报名记录上且不回写账号(self):
        self.assertSuccess(self.submit(self.sprint, unit="信息工程学院"), 201)
        self.assertEqual(Registration.objects.get().unit, "信息工程学院")
        self.athlete.refresh_from_db()
        self.assertEqual(self.athlete.unit, "体育学院", "报名时填的单位不应覆盖账号上的单位")

    def test_单位留空时保存为NULL(self):
        self.assertSuccess(self.submit(self.sprint, unit=""), 201)
        self.assertIsNone(Registration.objects.get().unit)

    def test_不传单位时保存为NULL(self):
        self.assertSuccess(self.submit(self.sprint), 201)
        self.assertIsNone(Registration.objects.get().unit)

    def test_单位两端的空白被去掉(self):
        self.assertSuccess(self.submit(self.sprint, unit="  信息工程学院  "), 201)
        self.assertEqual(Registration.objects.get().unit, "信息工程学院")

    def test_单位只有空白时保存为NULL(self):
        self.assertSuccess(self.submit(self.sprint, unit="   "), 201)
        self.assertIsNone(Registration.objects.get().unit)

    def test_单位超过100字时400并指向unit(self):
        self.assertFieldError(self.submit(self.sprint, unit="院" * 101), "unit")
        self.assertEqual(Registration.objects.count(), 0)


class RegistrationTimeTest(AthleteApiTest):
    """规则 R-01：只在报名时间之内可以提交"""

    def item_in(self, name, **hours):
        """造一场开赛在 10 天后的赛事和它的一个项目。

        hours 是 reg_start、reg_deadline 相对现在的小时数。
        """
        event = make_event(name, start=10, status=Event.Status.REGISTERING, **hours)
        return make_item(event, "男子 100 米")

    def test_过了报名截止时间不能报名(self):
        item = self.item_in("已截止", reg_start=-72, reg_deadline=-24)
        self.assertRejected(self.submit(item), item, "报名已截止")
        self.assertEqual(Registration.objects.count(), 0)

    def test_未到报名开始时间不能报名(self):
        item = self.item_in("还没开始", reg_start=24, reg_deadline=72)
        self.assertRejected(self.submit(item), item, "尚未到报名时间")
        self.assertEqual(Registration.objects.count(), 0)

    def test_没有报名截止时间不能报名(self):
        item = self.item_in("没填截止时间", reg_start=-72, reg_deadline=None)
        self.assertRejected(self.submit(item), item, "该赛事未开放报名")

    def test_没有报名开始时间时只看截止时间(self):
        item = self.item_in("手动开放", reg_start=None, reg_deadline=24)
        self.assertSuccess(self.submit(item), 201)

    def test_报名截止时间当刻仍可报名(self):
        created = RegistrationService.submit(
            self.athlete, [self.sprint.pk], now=self.event.reg_deadline
        )
        self.assertEqual(len(created), 1)

    def test_过了报名截止时间就不能报名(self):
        RegistrationService.submit(self.athlete, [self.sprint.pk], now=self.event.reg_deadline)
        with self.assertRaises(BusinessError) as raised:
            RegistrationService.submit(
                self.athlete,
                [self.quarter.pk],
                now=self.event.reg_deadline + timedelta(microseconds=1),
            )
        self.assertEqual(raised.exception.body["data"]["reason"], "报名已截止")
        self.assertEqual(Registration.objects.count(), 1, "只保存了截止前的那一条")

    def test_报名开始时间当刻即可报名(self):
        event = make_event(
            "即将开始", start=10, status=Event.Status.NOT_STARTED, reg_start=24, reg_deadline=72
        )
        item = make_item(event, "男子 100 米")
        created = RegistrationService.submit(self.athlete, [item.pk], now=event.reg_start)
        self.assertEqual(len(created), 1)

    def test_差一微秒没到报名开始时间也不能报名(self):
        event = make_event(
            "即将开始", start=10, status=Event.Status.NOT_STARTED, reg_start=24, reg_deadline=72
        )
        item = make_item(event, "男子 100 米")
        with self.assertRaises(BusinessError) as raised:
            RegistrationService.submit(
                self.athlete, [item.pk], now=event.reg_start - timedelta(microseconds=1)
            )
        self.assertEqual(raised.exception.body["data"]["reason"], "尚未到报名时间")


class CapacityTest(AthleteApiTest):
    """规则 R-02：报名人数（待审核与已通过之和）达到限报人数后不能再报"""

    def test_项目满员后不能再报名(self):
        for other in self.others[:3]:
            make_registration(other, self.sprint)
        self.assertRejected(self.submit(self.sprint), self.sprint, FULL_MESSAGE)
        self.assertEqual(self.sprint.registrations.count(), 3)

    def test_还差一个名额时仍可报名(self):
        for other in self.others[:2]:
            make_registration(other, self.sprint)
        self.assertSuccess(self.submit(self.sprint), 201)

    def test_待审核与已通过都占名额(self):
        make_registration(self.others[0], self.sprint)
        make_registration(self.others[1], self.sprint, status=APPROVED, reviewer=self.admin)
        make_registration(self.others[2], self.sprint)
        self.assertRejected(self.submit(self.sprint), self.sprint, FULL_MESSAGE)

    def test_已驳回的报名不占名额(self):
        make_registration(self.others[0], self.sprint, status=REJECTED, reviewer=self.admin)
        make_registration(self.others[1], self.sprint)
        make_registration(self.others[2], self.sprint, status=APPROVED, reviewer=self.admin)
        self.assertSuccess(self.submit(self.sprint), 201)

    def test_满员项目与其他项目一起提交时整次不保存(self):
        for other in self.others[:3]:
            make_registration(other, self.sprint)
        self.assertRejected(self.submit([self.double, self.sprint]), self.sprint, FULL_MESSAGE)
        self.assertFalse(Registration.objects.filter(user=self.athlete).exists())


class EntryLimitTest(AthleteApiTest):
    """规则 R-03：同一赛事中每名运动员最多报 2 个项目"""

    def test_一次报两个项目可以(self):
        self.assertSuccess(self.submit([self.sprint, self.double]), 201)

    def test_已报两个项目后不能再报(self):
        self.assertSuccess(self.submit([self.sprint, self.double]), 201)
        self.assertRejected(self.submit(self.quarter), self.quarter, LIMIT_MESSAGE)
        self.assertEqual(Registration.objects.filter(user=self.athlete).count(), 2)

    def test_一次提交三个项目时整次不保存(self):
        self.assertRejected(
            self.submit([self.sprint, self.double, self.quarter]), self.quarter, LIMIT_MESSAGE
        )
        self.assertEqual(Registration.objects.count(), 0)

    def test_待审核的报名占限报名额(self):
        make_registration(self.athlete, self.sprint)
        make_registration(self.athlete, self.double)
        self.assertRejected(self.submit(self.quarter), self.quarter, LIMIT_MESSAGE)

    def test_已通过的报名占限报名额(self):
        make_registration(self.athlete, self.sprint, status=APPROVED, reviewer=self.admin)
        make_registration(self.athlete, self.double, status=APPROVED, reviewer=self.admin)
        self.assertRejected(self.submit(self.quarter), self.quarter, LIMIT_MESSAGE)

    def test_已驳回的报名不占限报名额(self):
        make_registration(self.athlete, self.sprint, status=REJECTED, reviewer=self.admin)
        make_registration(self.athlete, self.double, status=REJECTED, reviewer=self.admin)
        self.assertSuccess(self.submit([self.sprint, self.quarter]), 201)

    def test_只算未驳回的报名(self):
        # 已驳回 2 条、已通过 1 条：只算已通过的那 1 条，所以还能再报 1 项，不能报 2 项
        make_registration(self.athlete, self.sprint, status=REJECTED, reviewer=self.admin)
        make_registration(self.athlete, self.double, status=REJECTED, reviewer=self.admin)
        make_registration(self.athlete, self.long_jump, status=APPROVED, reviewer=self.admin)
        self.assertRejected(self.submit([self.sprint, self.quarter]), self.quarter, LIMIT_MESSAGE)
        self.assertSuccess(self.submit(self.sprint), 201)

    def test_不同赛事分别计算限报项数(self):
        self.assertSuccess(self.submit([self.sprint, self.double]), 201)
        self.assertSuccess(self.submit(self.other_item), 201)
        self.assertEqual(Registration.objects.filter(user=self.athlete).count(), 3)


class DuplicateTest(AthleteApiTest):
    """规则 R-04：同一运动员在同一比赛项目下只能有一条占名额的报名；被驳回后可以重新报名"""

    def test_同一项目不能重复报名(self):
        self.assertSuccess(self.submit(self.sprint), 201)
        self.assertRejected(self.submit(self.sprint), self.sprint, DUPLICATE_MESSAGE)
        self.assertEqual(Registration.objects.filter(user=self.athlete).count(), 1)

    def test_审核通过后仍不能重复报名(self):
        make_registration(self.athlete, self.sprint, status=APPROVED, reviewer=self.admin)
        self.assertRejected(self.submit(self.sprint), self.sprint, DUPLICATE_MESSAGE)

    def test_被驳回后可以重新报名且保留原来的记录(self):
        make_registration(self.athlete, self.sprint, status=REJECTED, reviewer=self.admin)
        self.assertSuccess(self.submit(self.sprint), 201)
        statuses = set(
            self.sprint.registrations.filter(user=self.athlete).values_list("status", flat=True)
        )
        self.assertEqual(statuses, {PENDING, REJECTED})

    def test_重复的项目与其他项目一起提交时整次不保存(self):
        make_registration(self.athlete, self.sprint)
        self.assertRejected(self.submit([self.double, self.sprint]), self.sprint, DUPLICATE_MESSAGE)
        self.assertFalse(Registration.objects.filter(user=self.athlete, item=self.double).exists())

    def test_同一赛事的另一个项目不算重复(self):
        self.assertSuccess(self.submit(self.sprint), 201)
        self.assertSuccess(self.submit(self.double), 201)

    def test_别的运动员报同一项目不受影响(self):
        self.assertSuccess(self.submit(self.sprint), 201)
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.others[0]))
        self.assertSuccess(self.submit(self.sprint), 201)


class SubmitValidationTest(AthleteApiTest):
    def post(self, payload):
        return self.client.post(REGISTRATIONS_URL, payload)

    def test_比赛项目不存在时400并指向item_ids(self):
        body = self.assertFieldError(self.post(submit_payload([999999])), "item_ids")
        self.assertIn("比赛项目不存在：999999", body["data"]["item_ids"][0])
        self.assertIn("比赛项目：比赛项目不存在：999999", body["message"])
        self.assertEqual(Registration.objects.count(), 0)

    def test_一部分项目不存在时400并列出它们(self):
        body = self.assertFieldError(
            self.post(submit_payload([self.sprint, 999998, 999999])), "item_ids"
        )
        self.assertIn("比赛项目不存在：999998、999999", body["data"]["item_ids"][0])
        self.assertEqual(Registration.objects.count(), 0)

    def test_一次只能报名同一赛事的项目(self):
        body = self.assertFieldError(
            self.post(submit_payload([self.sprint, self.other_item])), "item_ids"
        )
        self.assertIn("一次只能报名同一赛事的比赛项目", body["data"]["item_ids"])
        self.assertEqual(Registration.objects.count(), 0)

    def test_重复的项目编号返回400(self):
        body = self.assertFieldError(
            self.post(submit_payload([self.sprint, self.sprint])), "item_ids"
        )
        self.assertIn("不能重复选择同一个比赛项目", body["data"]["item_ids"])

    def test_没有选择项目时400并指向item_ids(self):
        for payload in ({}, {"item_ids": []}):
            with self.subTest(payload=payload):
                self.assertFieldError(self.post(payload), "item_ids")

    def test_项目编号不是正整数时400并指向item_ids(self):
        for value in ("abc", 0, -1, 1.5, None):
            with self.subTest(value=value):
                self.assertFieldError(self.post({"item_ids": [self.sprint.pk, value]}), "item_ids")
        self.assertEqual(Registration.objects.count(), 0)

    def test_item_ids不是列表时400并指向item_ids(self):
        self.assertFieldError(self.post({"item_ids": self.sprint.pk}), "item_ids")


class SubmitPermissionTest(APITestCase, EnvelopeAssertions):
    """管理员、裁判、运动员各一人，一场正在报名的赛事下设一个项目"""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin")
        cls.judge = make_judge("judge01")
        cls.athlete = make_athlete("athlete01", student_no="20230001")
        cls.event = make_event(
            "运动会", start=10, status=Event.Status.REGISTERING, reg_start=-24, reg_deadline=120
        )
        cls.item = make_item(cls.event, "男子 100 米")

    def submit(self):
        return self.client.post(REGISTRATIONS_URL, submit_payload([self.item]))

    def test_未登录不能提交报名(self):
        self.assertEnvelope(self.submit(), 401, message="请先登录")

    def test_裁判默认不能提交报名(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.submit(), 403)
        self.assertEqual(Registration.objects.count(), 0)

    def test_运动员可以提交报名(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.assertSuccess(self.submit(), 201)

    def test_在线报名权限被收回后运动员不能提交(self):
        Role.objects.get(code="athlete").permissions.remove(
            Permission.objects.get(code="registration.submit")
        )
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.assertEnvelope(self.submit(), 403)
        self.assertEqual(Registration.objects.count(), 0)

    def test_权限恢复后下一次请求即可提交(self):
        role = Role.objects.get(code="athlete")
        permission = Permission.objects.get(code="registration.submit")
        role.permissions.remove(permission)
        role.permissions.add(permission)
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.athlete))
        self.assertSuccess(self.submit(), 201)
