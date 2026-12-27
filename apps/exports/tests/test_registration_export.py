"""F-22 报名表导出（需要 export.data）：GET /api/v1/exports/registrations。"""

from datetime import timedelta
from io import BytesIO

from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Permission, Role
from apps.accounts.tests.helpers import (
    EnvelopeAssertions,
    bearer,
    make_admin,
    make_athlete,
    make_judge,
)
from apps.events.tests.helpers import make_item, make_open_event, make_registration
from apps.registrations.models import Registration

EXPORT_URL = "/api/v1/exports/registrations"
XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HEADER = [
    "序号",
    "报名编号",
    "学号",
    "姓名",
    "学院 / 单位",
    "联系电话",
    "赛事",
    "组别",
    "比赛项目",
    "提交时间",
    "审核状态",
    "审核意见",
]
APPROVED, REJECTED = Registration.Status.APPROVED, Registration.Status.REJECTED


def local_time(moment):
    return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M")


def sheet_of(response):
    return load_workbook(BytesIO(response.content)).active


def rows_of(response):
    """把响应里的 Excel 读成二维列表（不含表头）"""
    return [list(row) for row in sheet_of(response).iter_rows(min_row=2, values_only=True)]


class ExportApiTest(APITestCase, EnvelopeAssertions):
    """self.client 以管理员身份调用。

    数据集：管理员、裁判各 1 人，运动员 3 人；两场正在报名的赛事，秋季运动会下设 100 米、跳远，
    冬季长跑赛下设 5 公里。共 4 条报名：
      秋季运动会·100 米：张伟（待审核，报名时填的单位是信息工程学院）、
                        李娜（已通过，报名时没填单位）
      秋季运动会·跳远：王芳（已驳回，意见「不符合参赛条件」）
      冬季长跑赛·5 公里：张伟（待审核）
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("admin", real_name="系统管理员")
        cls.judge = make_judge("judge01")
        cls.zhang = make_athlete(
            "athlete01",
            real_name="张伟",
            student_no="20230001",
            unit="体育学院",
            phone="13812345678",
        )
        cls.li = make_athlete(
            "athlete02",
            real_name="李娜",
            student_no="20230002",
            unit="机械工程学院",
            phone="13900000002",
        )
        cls.wang = make_athlete(
            "athlete03", real_name="王芳", student_no="20230003", unit="外国语学院"
        )
        cls.meet = make_open_event("2026 年校秋季田径运动会")
        cls.sprint = make_item(cls.meet, "男子 100 米")
        cls.long_jump = make_item(cls.meet, "男子跳远")
        cls.winter_run = make_open_event("2026 年校园冬季长跑赛", start=20)
        cls.five_k = make_item(cls.winter_run, "男子 5 公里")
        cls.zhang_sprint = make_registration(
            cls.zhang, cls.sprint, reg_no="BM20261103021", unit="信息工程学院"
        )
        cls.li_sprint = make_registration(
            cls.li,
            cls.sprint,
            reg_no="BM20261103117",
            unit=None,
            status=APPROVED,
            reviewer=cls.admin,
            remark="通过",
        )
        cls.wang_jump = make_registration(
            cls.wang,
            cls.long_jump,
            reg_no="BM20261112093",
            status=REJECTED,
            reviewer=cls.admin,
            remark="不符合参赛条件",
        )
        # 提交时间依次相差一小时，排序不依赖插入时的时钟精度
        base = timezone.now().replace(microsecond=0)
        for registration, hours in ((cls.zhang_sprint, 2), (cls.li_sprint, 1), (cls.wang_jump, 0)):
            registration.submitted_at = base - timedelta(hours=hours)
            registration.save(update_fields=["submitted_at"])
        make_registration(cls.zhang, cls.five_k, reg_no="BM20261112015")

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))

    def export(self, **params):
        return self.client.get(EXPORT_URL, {"event_id": self.meet.pk, **params})


class ExportFileTest(ExportApiTest):
    def test_导出返回xlsx文件(self):
        response = self.export()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], XLSX_CONTENT_TYPE)
        self.assertTrue(response.content.startswith(b"PK"), "xlsx 是 zip 格式，文件以 PK 开头")

    def test_响应头要求浏览器下载并给出中文文件名(self):
        disposition = self.export()["Content-Disposition"]
        self.assertTrue(disposition.startswith("attachment; filename=registrations_"))
        self.assertIn(
            "filename*=UTF-8''%E6%8A%A5%E5%90%8D%E8%A1%A8_",
            disposition,
            "filename* 里是「报名表_」",
        )

    def test_工作表名与表头(self):
        sheet = sheet_of(self.export())
        self.assertEqual(sheet.title, "报名表")
        self.assertEqual([cell.value for cell in sheet[1]], HEADER)

    def test_只导出所选赛事的报名(self):
        self.assertEqual(
            len(rows_of(self.export())), 3, "秋季运动会共 3 条，另一场赛事的 1 条不在内"
        )

    def test_一行的内容(self):
        row = rows_of(self.export())[0]
        self.assertEqual(
            row,
            [
                1,
                "BM20261103021",
                "20230001",
                "张伟",
                "信息工程学院",
                "13812345678",
                "2026 年校秋季田径运动会",
                "男子组",
                "男子 100 米",
                local_time(self.zhang_sprint.submitted_at),
                "待审核",
                None,
            ],
        )

    def test_没有填单位的报名导出账号上的单位(self):
        row = rows_of(self.export())[1]
        self.assertEqual(row[4], "机械工程学院", "李娜报名时没填单位，取账号上的")

    def test_报名时填写的单位优先于账号上的单位(self):
        self.assertEqual(rows_of(self.export())[0][4], "信息工程学院", "张伟账号上的单位是体育学院")

    def test_已审核的报名带审核状态与意见(self):
        rows = rows_of(self.export())
        self.assertEqual(rows[1][10:], ["已通过", "通过"])
        self.assertEqual(rows[2][10:], ["已驳回", "不符合参赛条件"])

    def test_没有联系电话时留空(self):
        # Excel 里的空白单元格读回来是 None
        self.assertIsNone(rows_of(self.export())[2][5])

    def test_序号从1开始连续(self):
        self.assertEqual([row[0] for row in rows_of(self.export())], [1, 2, 3])

    def test_按比赛项目与提交时间排列(self):
        self.assertEqual(
            [row[1] for row in rows_of(self.export())],
            ["BM20261103021", "BM20261103117", "BM20261112093"],
        )


class ExportFilterTest(ExportApiTest):
    def test_按项目缩小范围(self):
        rows = rows_of(self.export(item_id=self.long_jump.pk))
        self.assertEqual([row[1] for row in rows], ["BM20261112093"])

    def test_按审核状态缩小范围(self):
        rows = rows_of(self.export(status="已通过"))
        self.assertEqual([row[1] for row in rows], ["BM20261103117"])

    def test_项目与状态一起筛选(self):
        rows = rows_of(self.export(item_id=self.sprint.pk, status="待审核"))
        self.assertEqual([row[1] for row in rows], ["BM20261103021"])

    def test_没有符合条件的报名时只有表头(self):
        response = self.export(status="已驳回", item_id=self.sprint.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rows_of(response), [])

    def test_导出另一场赛事(self):
        response = self.client.get(EXPORT_URL, {"event_id": self.winter_run.pk})
        self.assertEqual([row[1] for row in rows_of(response)], ["BM20261112015"])


class ExportValidationTest(ExportApiTest):
    def test_缺少赛事时400并指向event_id(self):
        self.assertFieldError(self.client.get(EXPORT_URL), "event_id")

    def test_赛事不存在时404(self):
        self.assertEnvelope(self.client.get(EXPORT_URL, {"event_id": 999999}), 404)

    def test_项目不存在时404(self):
        self.assertEnvelope(self.export(item_id=999999), 404)

    def test_项目不属于该赛事时400并指向item_id(self):
        self.assertFieldError(self.export(item_id=self.five_k.pk), "item_id")

    def test_状态值非法时400并指向status(self):
        self.assertFieldError(self.export(status="全部"), "status")

    def test_出错时返回的是统一JSON响应体而不是文件(self):
        response = self.client.get(EXPORT_URL)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()["code"], 400)


class ExportPermissionTest(ExportApiTest):
    def test_未登录不能导出(self):
        self.assertEnvelope(
            APIClient().get(EXPORT_URL, {"event_id": self.meet.pk}), 401, message="请先登录"
        )

    def test_运动员不能导出(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.zhang))
        self.assertEnvelope(self.export(), 403)

    def test_裁判默认不能导出(self):
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.export(), 403)

    def test_被授予数据导出权限的裁判可以导出(self):
        Role.objects.get(code="judge").permissions.add(Permission.objects.get(code="export.data"))
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEqual(self.export().status_code, 200)

    def test_权限被收回后下一次请求即被拒绝(self):
        role = Role.objects.get(code="judge")
        permission = Permission.objects.get(code="export.data")
        role.permissions.add(permission)
        role.permissions.remove(permission)
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.judge))
        self.assertEnvelope(self.export(), 403)

    def test_导出地址只提供GET(self):
        for method in ("post", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(EXPORT_URL, {"event_id": self.meet.pk})
                self.assertEnvelope(response, 405)
